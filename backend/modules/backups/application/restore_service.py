"""Guided restore (implements ``BackupRestore`` and ``RestoreRunner``): FR-01-09, US 1.13, 1.14.

1. ``start``: a new process in VERIFYING; the isolated test runs in the background.
2. ``run_verification``: integrity (SHA-256) → rebuild the dump (full, or base + difference) →
   load it into a temporary database (sandbox) and check it → VERIFIED or VERIFICATION_FAILED.
3. ``confirm`` (typing "RESTAURAR", within 30 minutes) or ``cancel`` (production intact).
4. ``run_restore``: maintenance mode → optional backup of the current state → integrity again →
   production replaced all at once (or left intact on failure) → everybody signs in again →
   audit RESTORED and an email to the Administradores → maintenance mode off.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from modules.backups.application.backup_service import BackupService
from modules.backups.domain.backup import local
from modules.backups.domain.exceptions import BackupNotFound
from modules.backups.domain.restore import RestoreNotAllowed, RestoreProcess, RestoreStatus
from modules.backups.ports.inbound.backup_use_cases import (
    BackupRestore,
    RestoreRunner,
    RestoreView,
)
from modules.backups.ports.outbound.ports import (
    BackupRepository,
    DatabaseRestorer,
    MaintenanceMode,
    RestoreJobs,
    RestoreRepository,
    SandboxDatabase,
    SessionCloser,
)
from modules.shared_kernel.domain.audit import (
    ActorType,
    AuditAction,
    AuditRecord,
    OperationResult,
)
from modules.shared_kernel.domain.exceptions import DomainError, NotFoundError
from modules.shared_kernel.domain.security import Actor, Permission, RoleType
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger

logger = logging.getLogger(__name__)
RECENT_PROCESSES = 10


class RestoreNotFound(NotFoundError):
    default_message = "El proceso de restauración no existe."


def restore_view(process: RestoreProcess, now: datetime) -> RestoreView:
    expires = process.verification_expires_at()
    return RestoreView(
        id=process.id,
        backup_id=process.backup_id,
        backup_file_name=process.backup_file_name,
        status=process.status.value,
        verification_message=process.verification_message,
        failure_detail=process.failure_detail,
        requested_by_name=process.requested_by_name,
        started_at=process.started_at,
        verified_at=process.verified_at,
        verification_expires_at=expires if process.status is RestoreStatus.VERIFIED else None,
        finished_at=process.finished_at,
        with_safety_backup=process.with_safety_backup,
        safety_backup_file_name=process.safety_backup_file_name,
        can_confirm=process.status is RestoreStatus.VERIFIED
        and expires is not None
        and now <= expires,
        can_cancel=process.status in (RestoreStatus.VERIFYING, RestoreStatus.VERIFIED),
    )


class RestoreService(BackupRestore, RestoreRunner):
    def __init__(
        self,
        *,
        processes: RestoreRepository,
        backups: BackupRepository,
        backup_service: BackupService,
        sandbox: SandboxDatabase,
        restorer: DatabaseRestorer,
        maintenance: MaintenanceMode,
        sessions: SessionCloser,
        jobs: RestoreJobs,
        audit_logger: AuditLogger,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._processes = processes
        self._backups = backups
        self._backup_service = backup_service
        self._sandbox = sandbox
        self._restorer = restorer
        self._maintenance = maintenance
        self._sessions = sessions
        self._jobs = jobs
        self._audit = audit_logger
        self._now = clock

    # --- Screen (BACKUP_RESTORE) ---------------------------------------------------------------

    def start(self, actor: Actor, backup_id: UUID) -> RestoreView:
        actor.require(Permission.BACKUP_RESTORE)
        backup = self._backups.get(backup_id)
        if backup is None:
            raise BackupNotFound()
        active = self._processes.active()
        if active is not None:
            raise RestoreNotAllowed(
                f"Ya hay una restauración en curso ({active.backup_file_name}). "
                "Termínela o cancélela antes de iniciar otra."
            )
        process = RestoreProcess(
            backup_id=backup.id,
            backup_file_name=backup.file_name,
            requested_by_id=actor.user_id,
            requested_by_name=actor.display_name or actor.role.value,
            requested_by_role=actor.role.value,
            started_at=self._now(),
        )
        self._processes.add(process)
        self._log(AuditAction.CREATED, actor, process, "Inicio de la verificación aislada")
        self._jobs.verify_later(process.id)
        return restore_view(process, self._now())

    def get(self, actor: Actor, process_id: UUID) -> RestoreView:
        actor.require(Permission.BACKUP_RESTORE)
        return restore_view(self._get_or_fail(process_id), self._now())

    def recent(self, actor: Actor) -> list[RestoreView]:
        actor.require(Permission.BACKUP_RESTORE)
        now = self._now()
        return [restore_view(p, now) for p in self._processes.latest(RECENT_PROCESSES)]

    def confirm(
        self, actor: Actor, process_id: UUID, confirmation: str, with_safety_backup: bool
    ) -> RestoreView:
        actor.require(Permission.BACKUP_RESTORE)
        process = self._get_or_fail(process_id)
        process.confirm(confirmation, with_safety_backup, self._now())
        self._processes.update(process)
        self._log(
            AuditAction.STATUS_CHANGED,
            actor,
            process,
            "Restauración confirmada"
            + ("" if with_safety_backup else " sin respaldo previo del estado actual"),
        )
        self._jobs.restore_later(process.id)
        return restore_view(process, self._now())

    def cancel(self, actor: Actor, process_id: UUID) -> RestoreView:
        actor.require(Permission.BACKUP_RESTORE)
        process = self._get_or_fail(process_id)
        process.cancel(self._now())
        self._processes.update(process)
        self._log(AuditAction.CANCELLED, actor, process, "Restauración cancelada")
        return restore_view(process, self._now())

    # --- Background ----------------------------------------------------------------------------

    def run_verification(self, process_id: UUID) -> None:
        process = self._processes.get(process_id)
        if process is None or process.status is not RestoreStatus.VERIFYING:
            return  # cancelled meanwhile, or already done
        try:
            dump = self._backup_service.dump_of(process.backup_id)
            report = self._sandbox.test(dump)
            ok, detail = report.ok, report.detail
        except DomainError as error:
            ok, detail = False, error.message
        except Exception as error:  # noqa: BLE001 - every failure must reach the screen
            logger.exception("Restore verification failed")
            ok, detail = False, f"error inesperado ({type(error).__name__})."
        current = self._processes.get(process_id)
        if current is None or current.status is not RestoreStatus.VERIFYING:
            return  # cancelled while the test was running
        current.record_verification(ok, detail, self._now())
        self._processes.update(current)
        self._log(
            AuditAction.STATUS_CHANGED,
            None,
            current,
            current.verification_message + (f": {detail}" if detail and not ok else ""),
            OperationResult.SUCCESS if ok else OperationResult.FAILURE,
        )

    def run_restore(self, process_id: UUID) -> None:
        process = self._processes.get(process_id)
        if process is None or process.status is not RestoreStatus.CONFIRMED:
            return
        actor = Actor.for_role(
            RoleType(process.requested_by_role),
            user_id=process.requested_by_id,
            display_name=process.requested_by_name,
        )
        self._maintenance.start()
        try:
            if process.with_safety_backup:
                safety = self._backup_service.backup_before_restore(actor)
                process.safety_backup_file_name = safety.file_name
                self._processes.update(process)  # kept: restore processes survive the restore
            dump = self._backup_service.dump_of(process.backup_id)
            self._restorer.restore(dump)
        except Exception as error:  # noqa: BLE001 - production is intact; tell the admins
            detail = error.message if isinstance(error, DomainError) else str(error)
            logger.exception("Restore failed; production left intact")
            process.fail(detail or "error inesperado.", self._now())
            self._processes.update(process)
            self._log(AuditAction.RESTORED, actor, process, detail, OperationResult.FAILURE)
            self._backup_service.alert_administrators(
                "Restauración fallida",
                f"La restauración del respaldo {process.backup_file_name} falló y se canceló: "
                f"{detail}\n\nEl sistema quedó exactamente como estaba antes.",
            )
            self._maintenance.end()
            return

        # From here on the database is the restored one (with this process kept in it).
        process.complete(self._now())
        self._processes.update(process)
        self._sessions.close_all_sessions()
        self._log(AuditAction.RESTORED, actor, process, "Restauración completada")
        safety_line = (
            f"Antes de restaurar se guardó el estado anterior en {process.safety_backup_file_name}."
            if process.with_safety_backup
            else "Se restauró sin respaldo previo del estado anterior."
        )
        self._backup_service.alert_administrators(
            f"Sistema restaurado desde el respaldo {process.backup_file_name}",
            f"{process.requested_by_name} restauró el sistema desde el respaldo "
            f"{process.backup_file_name} el {local(self._now()):%d/%m/%Y a las %H:%M}.\n"
            f"{safety_line}\n\nTodas las sesiones se cerraron: inicie sesión de nuevo.",
        )
        self._maintenance.end()

    # --- Helpers -------------------------------------------------------------------------------

    def _get_or_fail(self, process_id: UUID) -> RestoreProcess:
        process = self._processes.get(process_id)
        if process is None:
            raise RestoreNotFound()
        return process

    def _log(
        self,
        action: AuditAction,
        actor: Actor | None,
        process: RestoreProcess,
        reason: str,
        result: OperationResult = OperationResult.SUCCESS,
    ) -> None:
        self._audit.log(
            AuditRecord(
                action=action,
                entity_type="RestoreProcess",
                entity_id=str(process.id),
                actor=actor,
                actor_type=None if actor else ActorType.SYSTEM,
                actor_label=None if actor else "restauración de respaldos",
                new_values={
                    "backup": process.backup_file_name,
                    "status": process.status.value,
                    "with_safety_backup": process.with_safety_backup,
                    "safety_backup": process.safety_backup_file_name or None,
                },
                reason=reason,
                result=result,
            )
        )
