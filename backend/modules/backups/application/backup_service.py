"""Backup use cases (implements ``BackupInventory`` and ``ScheduledBackups``): FR-01-07, FR-01-08.

Making a backup: ``pg_dump`` → full (gzip) or differential (``xdelta3`` against the month's full
base) → AES-256-GCM → SHA-256 of the encrypted bytes → local folder → read back and verified →
retention plan (types and purge) → audit. A failure of the scheduled backup is audited and emailed
to the Administradores ("Fallo en la ejecución del respaldo automático del [Fecha]"), once per
missed 18:00; it is retried at most ``MAX_ATTEMPTS_PER_SLOT`` times.
"""

import gzip
import hashlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from modules.backups.domain.backup import (
    BackupFile,
    BackupKind,
    IntegrityStatus,
    backup_file_name,
    last_due_slot,
    local,
    needs_full_backup,
    plan_retention,
)
from modules.backups.domain.exceptions import (
    BackupCorrupted,
    BackupFailed,
    BackupInProgress,
    BackupNotFound,
)
from modules.backups.ports.inbound.backup_use_cases import (
    BACKUP_TYPES,
    INTEGRITY_STATUSES,
    BackupContent,
    BackupFilters,
    BackupIndicators,
    BackupInventory,
    BackupNowResult,
    BackupStatusView,
    BackupView,
    DownloadResult,
    ScheduledBackups,
    ScheduledRun,
    VerificationRun,
)
from modules.backups.ports.outbound.ports import (
    AlertRecipients,
    BackupCipher,
    BackupLock,
    BackupRepository,
    BackupSearch,
    BackupStorage,
    BackupToolError,
    DatabaseDumper,
    DeltaEncoder,
    FailedRuns,
)
from modules.shared_kernel.domain.audit import ActorType, AuditAction, AuditRecord, OperationResult
from modules.shared_kernel.domain.document_numbers import BUSINESS_TIMEZONE
from modules.shared_kernel.domain.exceptions import ValidationError
from modules.shared_kernel.domain.notifications import EmailMessage
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor, Permission
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger
from modules.shared_kernel.ports.outbound.notifier import Notifier

logger = logging.getLogger(__name__)

MAX_ATTEMPTS_PER_SLOT = 3
SYSTEM_LABEL = "respaldo programado"
MB = 1024 * 1024


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class BackupService(BackupInventory, ScheduledBackups, BackupIndicators):
    def __init__(
        self,
        *,
        repository: BackupRepository,
        dumper: DatabaseDumper,
        encoder: DeltaEncoder,
        cipher: BackupCipher,
        storage: BackupStorage,
        lock: BackupLock,
        failed_runs: FailedRuns,
        recipients: AlertRecipients,
        notifier: Notifier,
        audit_logger: AuditLogger,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._repository = repository
        self._dumper = dumper
        self._encoder = encoder
        self._cipher = cipher
        self._storage = storage
        self._lock = lock
        self._failed_runs = failed_runs
        self._recipients = recipients
        self._notifier = notifier
        self._audit = audit_logger
        self._now = clock

    # --- Inventory (Administrador, Superadministrador) ----------------------------------------

    def list_backups(
        self, actor: Actor, filters: BackupFilters, page_request: PageRequest
    ) -> Page[BackupView]:
        actor.require(Permission.BACKUP_MANAGE)
        page = self._repository.search(self._search(filters), page_request)
        bases = self._base_names(page.items)
        return Page([self._view(b, bases) for b in page.items], page.total, page.request)

    def backup_now(self, actor: Actor) -> BackupNowResult:
        actor.require(Permission.BACKUP_MANAGE)
        with self._lock.acquire() as acquired:
            if not acquired:
                raise BackupInProgress()
            try:
                backup = self._make_backup(actor)
            except BackupToolError as error:
                self._log_failure(actor, str(error))
                return BackupNowResult(error=BackupFailed(str(error)))
        return BackupNowResult(backup=self._view(backup, self._base_names([backup])))

    def verify(self, actor: Actor, backup_id: UUID) -> BackupView:
        actor.require(Permission.BACKUP_MANAGE)
        backup = self._get_or_fail(backup_id)
        self._verify(backup, actor)
        return self._view(backup, self._base_names([backup]))

    def download(self, actor: Actor, backup_id: UUID) -> DownloadResult:
        actor.require(Permission.BACKUP_MANAGE)
        backup = self._get_or_fail(backup_id)
        content = self._verify(backup, actor)
        if content is None:
            # Returned, not raised: the "Corrupto" status just recorded must be kept.
            return DownloadResult(error=BackupCorrupted())
        self._audit.log(
            AuditRecord(
                action=AuditAction.EXPORTED,
                entity_type="BackupFile",
                entity_id=str(backup.id),
                actor=actor,
                new_values={"file_name": backup.file_name, "downloaded": True},
            )
        )
        return DownloadResult(content=BackupContent(backup.file_name, content))

    # --- Scheduled (Celery Beat) ---------------------------------------------------------------

    def run_if_due(self) -> ScheduledRun:
        now = self._now()
        slot = last_due_slot(now)
        latest = self._repository.latest()
        if latest is not None and latest.created_at >= slot:
            return ScheduledRun(ran=False)
        if self._failed_runs.count(slot) >= MAX_ATTEMPTS_PER_SLOT:
            return ScheduledRun(ran=False, error="Se agotaron los reintentos de este respaldo.")
        with self._lock.acquire() as acquired:
            if not acquired:
                return ScheduledRun(ran=False)
            try:
                backup = self._make_backup(None)
            except Exception as error:  # noqa: BLE001 - any failure must reach the admins
                detail = str(error) if isinstance(error, BackupToolError) else "error inesperado"
                logger.exception("Scheduled backup failed")
                self._log_failure(None, detail)
                if self._failed_runs.record(slot) == 1:  # one email per missed 18:00
                    self._alert_failure(slot)
                return ScheduledRun(ran=True, error=detail)
        return ScheduledRun(ran=True, backup_id=backup.id)

    def verify_all(self) -> VerificationRun:
        corrupted = 0
        backups = self._repository.all()
        for backup in backups:
            if self._verify(backup, None) is None:
                corrupted += 1
        return VerificationRun(len(backups), corrupted)

    # --- Reports module ------------------------------------------------------------------------

    def status(self) -> BackupStatusView:
        backups = self._repository.all()
        latest = backups[-1] if backups else None
        return BackupStatusView(
            latest_file_name=latest.file_name if latest else None,
            latest_created_at=latest.created_at if latest else None,
            latest_integrity=latest.integrity_status.value if latest else None,
            corrupted=sum(b.integrity_status is IntegrityStatus.CORRUPTED for b in backups),
        )

    # --- Used by the restore (same module) ------------------------------------------------------

    def dump_of(self, backup_id: UUID) -> bytes:
        """The plain SQL dump a backup holds, after checking its SHA-256 (and its base's).
        Raises ``BackupCorrupted`` or ``BackupToolError``."""
        backup = self._get_or_fail(backup_id)
        content = self._verify(backup, None)
        if content is None:
            raise BackupCorrupted()
        plain = self._cipher.decrypt(content)
        if backup.kind is BackupKind.FULL:
            return gzip.decompress(plain)
        base = self._repository.get(backup.base_backup_id) if backup.base_backup_id else None
        base_content = self._verify(base, None) if base is not None else None
        if base_content is None:
            raise BackupCorrupted(
                "La copia completa de la que depende este respaldo diferencial no está "
                "disponible o está corrupta."
            )
        return self._encoder.decode(gzip.decompress(self._cipher.decrypt(base_content)), plain)

    def backup_before_restore(self, actor: Actor) -> BackupFile:
        """The optional backup of the current state taken right before a restore."""
        with self._lock.acquire() as acquired:
            if not acquired:
                raise BackupInProgress()
            return self._make_backup(actor)

    def alert_administrators(self, subject: str, body: str) -> None:
        self._email(subject, body)

    # --- Making a backup -----------------------------------------------------------------------

    def _make_backup(self, actor: Actor | None) -> BackupFile:
        now = self._now()
        dump = self._dumper.dump()
        base, base_content = self._usable_base(now)
        if base is None:
            kind, payload, base_id = BackupKind.FULL, gzip.compress(dump), None
        else:
            base_dump = gzip.decompress(self._cipher.decrypt(base_content))
            payload = self._encoder.encode(base_dump, dump)
            kind, base_id = BackupKind.DIFFERENTIAL, base.id
        encrypted = self._cipher.encrypt(payload)
        name = backup_file_name(now, kind)
        key = self._storage.write(name, encrypted)
        backup = BackupFile(
            file_name=name,
            created_at=now,
            kind=kind,
            size_bytes=len(encrypted),
            sha256=sha256(encrypted),
            storage_key=key,
            base_backup_id=base_id,
            created_by_id=actor.user_id if actor else None,
            created_by_name=(actor.display_name or actor.role.value) if actor else "",
        )
        # Verified right away (step 6a): what was written must read back identical.
        if self._read_hash(backup) != backup.sha256:
            self._storage.delete(key)
            raise BackupToolError("el archivo guardado no coincide con el generado.")
        backup.integrity_status = IntegrityStatus.VALID
        backup.last_verified_at = now
        self._repository.add(backup)
        self._audit.log(
            AuditRecord(
                action=AuditAction.BACKUP,
                entity_type="BackupFile",
                entity_id=str(backup.id),
                actor=actor,
                actor_type=None if actor else ActorType.SYSTEM,
                actor_label=None if actor else SYSTEM_LABEL,
                new_values={
                    "file_name": name,
                    "kind": kind.value,
                    "size_bytes": backup.size_bytes,
                    "sha256": backup.sha256,
                    "manual": actor is not None,
                },
            )
        )
        self._apply_retention(now)
        return backup

    def _usable_base(self, now: datetime) -> tuple[BackupFile | None, bytes]:
        """The month's full backup and its bytes, if it still reads back intact; otherwise
        ``(None, b"")``: a new full backup is made."""
        latest_full = self._repository.latest_full()
        if needs_full_backup(latest_full, now):
            return None, b""
        try:
            content = self._storage.read(latest_full.storage_key)
        except BackupToolError:
            content = None
        if content is not None and sha256(content) == latest_full.sha256:
            return latest_full, content
        self._mark_corrupted(latest_full, now, None)
        return None, b""

    def _apply_retention(self, now: datetime) -> None:
        backups = self._repository.all()
        plan = plan_retention(backups, now)
        by_id = {b.id: b for b in backups}
        for backup_id, backup_type in plan.types.items():
            backup = by_id[backup_id]
            if backup.backup_type is not backup_type:
                backup.backup_type = backup_type
                self._repository.update(backup)
        for backup_id in plan.to_delete:
            backup = by_id[backup_id]
            self._storage.delete(backup.storage_key)
            self._repository.delete(backup_id)
            self._audit.log(
                AuditRecord(
                    action=AuditAction.DELETED,
                    entity_type="BackupFile",
                    entity_id=str(backup_id),
                    actor=None,
                    actor_type=ActorType.SYSTEM,
                    actor_label="rotación de respaldos",
                    old_values={"file_name": backup.file_name, "type": backup.backup_type.value},
                    reason="Fuera del esquema de retención (FR-01-07).",
                )
            )

    # --- Integrity -----------------------------------------------------------------------------

    def _read_hash(self, backup: BackupFile) -> str | None:
        try:
            return sha256(self._storage.read(backup.storage_key))
        except BackupToolError:
            return None

    def _verify(self, backup: BackupFile, actor: Actor | None) -> bytes | None:
        """Returns the stored bytes if they are intact, ``None`` if corrupted or unreadable."""
        try:
            content = self._storage.read(backup.storage_key)
        except BackupToolError:
            content = None
        now = self._now()
        if content is None or sha256(content) != backup.sha256:
            self._mark_corrupted(backup, now, actor)
            return None
        backup.record_verification(backup.sha256, now)
        self._repository.update(backup)
        return content

    def _mark_corrupted(self, backup: BackupFile, now: datetime, actor: Actor | None) -> None:
        newly = backup.record_verification(None, now)
        self._repository.update(backup)
        if not newly:
            return
        self._audit.log(
            AuditRecord(
                action=AuditAction.STATUS_CHANGED,
                entity_type="BackupFile",
                entity_id=str(backup.id),
                actor=actor,
                actor_type=None if actor else ActorType.SYSTEM,
                actor_label=None if actor else "verificación de respaldos",
                new_values={"file_name": backup.file_name, "integrity_status": "CORRUPTED"},
                result=OperationResult.FAILURE,
            )
        )
        self._email(
            f"Respaldo corrupto: {backup.file_name}",
            f"La verificación de integridad (SHA-256) del respaldo {backup.file_name}, creado el "
            f"{local(backup.created_at):%d/%m/%Y a las %H:%M}, falló: el archivo no coincide con "
            "la firma registrada o no se pudo leer. Ya no se puede descargar ni restaurar.\n\n"
            "Revise la carpeta de respaldos y genere un respaldo nuevo con «Respaldar ahora».",
        )

    # --- Failures and alerts -------------------------------------------------------------------

    def _log_failure(self, actor: Actor | None, detail: str) -> None:
        self._audit.log(
            AuditRecord(
                action=AuditAction.BACKUP,
                entity_type="BackupFile",
                entity_id="-",
                actor=actor,
                actor_type=None if actor else ActorType.SYSTEM,
                actor_label=None if actor else SYSTEM_LABEL,
                new_values={"manual": actor is not None},
                reason=detail,
                result=OperationResult.FAILURE,
            )
        )

    def _alert_failure(self, slot: datetime) -> None:
        day = f"{local(slot):%d/%m/%Y}"
        self._email(
            f"Fallo en la ejecución del respaldo automático del {day}",
            f"Fallo en la ejecución del respaldo automático del {day}.\n\n"
            "El respaldo no aparece en el inventario. Revise el sistema y, cuando esté "
            "disponible, genere uno con «Respaldar ahora» en el módulo de Respaldos.",
        )

    def _email(self, subject: str, body: str) -> None:
        recipients = tuple(self._recipients.administrator_emails())
        if recipients:
            self._notifier.send(EmailMessage(to=recipients, subject=subject, body=body))

    # --- Helpers -------------------------------------------------------------------------------

    def _get_or_fail(self, backup_id: UUID) -> BackupFile:
        backup = self._repository.get(backup_id)
        if backup is None:
            raise BackupNotFound()
        return backup

    @staticmethod
    def _search(filters: BackupFilters) -> BackupSearch:
        errors: dict[str, list[str]] = {}
        if (
            filters.created_from
            and filters.created_to
            and filters.created_from > filters.created_to
        ):
            errors["created_to"] = ["La fecha final no puede ser anterior a la inicial."]
        for name, value in (
            ("min_size_mb", filters.min_size_mb),
            ("max_size_mb", filters.max_size_mb),
        ):
            if value is not None and value < 0:
                errors[name] = ["El tamaño no puede ser negativo."]
        if (
            filters.min_size_mb is not None
            and filters.max_size_mb is not None
            and filters.min_size_mb > filters.max_size_mb
        ):
            errors["max_size_mb"] = ["El tamaño máximo no puede ser menor que el mínimo."]
        if filters.backup_type and filters.backup_type not in BACKUP_TYPES:
            errors["backup_type"] = ["Tipo de respaldo no válido."]
        if filters.integrity_status and filters.integrity_status not in INTEGRITY_STATUSES:
            errors["integrity_status"] = ["Estado de integridad no válido."]
        if errors:
            raise ValidationError(errors, next(iter(errors.values()))[0])

        def start_of(day):
            return datetime.combine(day, time.min, tzinfo=BUSINESS_TIMEZONE)

        return BackupSearch(
            created_from=start_of(filters.created_from) if filters.created_from else None,
            created_to=(
                start_of(filters.created_to) + timedelta(days=1) if filters.created_to else None
            ),
            min_size_bytes=(
                int(filters.min_size_mb * MB) if filters.min_size_mb is not None else None
            ),
            max_size_bytes=(
                int(filters.max_size_mb * MB) if filters.max_size_mb is not None else None
            ),
            backup_type=filters.backup_type or None,
            integrity_status=filters.integrity_status or None,
        )

    def _base_names(self, backups: list[BackupFile]) -> dict[UUID, str]:
        names: dict[UUID, str] = {}
        for base_id in {b.base_backup_id for b in backups if b.base_backup_id}:
            base = self._repository.get(base_id)
            if base is not None:
                names[base_id] = base.file_name
        return names

    @staticmethod
    def _view(backup: BackupFile, bases: dict[UUID, str]) -> BackupView:
        return BackupView(
            id=backup.id,
            file_name=backup.file_name,
            created_at=backup.created_at,
            size_mb=backup.size_mb,
            backup_type=backup.backup_type.value,
            kind=backup.kind.value,
            base_file_name=bases.get(backup.base_backup_id) if backup.base_backup_id else None,
            integrity_status=backup.integrity_status.value,
            last_verified_at=backup.last_verified_at,
            created_by_name=backup.created_by_name,
        )
