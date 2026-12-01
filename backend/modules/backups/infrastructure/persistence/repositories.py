"""PostgreSQL adapter of the backup inventory, the cache adapter of failed runs and the adapter
that asks the user accounts module for the administrators' emails."""

from datetime import datetime
from uuid import UUID

from django.core.cache import cache

from modules.backups.domain.backup import BackupFile, BackupKind, BackupType, IntegrityStatus
from modules.backups.domain.restore import ACTIVE_STATUSES, RestoreProcess, RestoreStatus
from modules.backups.infrastructure.models import BackupFileModel, RestoreProcessModel
from modules.backups.ports.outbound.ports import (
    AlertRecipients,
    BackupRepository,
    BackupSearch,
    FailedRuns,
    RestoreRepository,
)
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.user_accounts.ports.inbound.administrator_directory import AdministratorDirectory


def _to_domain(model: BackupFileModel) -> BackupFile:
    return BackupFile(
        id=model.id,
        file_name=model.file_name,
        created_at=model.created_at,
        kind=BackupKind(model.kind),
        size_bytes=model.size_bytes,
        sha256=model.sha256_hash,
        storage_key=model.storage_path,
        base_backup_id=model.base_backup_id,
        backup_type=BackupType(model.backup_type),
        integrity_status=IntegrityStatus(model.integrity_status),
        last_verified_at=model.last_verified_at,
        created_by_id=model.created_by_id,
        created_by_name=model.created_by_name,
    )


class DjangoBackupRepository(BackupRepository):
    def add(self, backup: BackupFile) -> None:
        BackupFileModel.objects.create(
            id=backup.id,
            file_name=backup.file_name,
            created_at=backup.created_at,
            size_bytes=backup.size_bytes,
            backup_type=backup.backup_type.value,
            kind=backup.kind.value,
            base_backup_id=backup.base_backup_id,
            sha256_hash=backup.sha256,
            integrity_status=backup.integrity_status.value,
            storage_path=backup.storage_key,
            last_verified_at=backup.last_verified_at,
            created_by_id=backup.created_by_id,
            created_by_name=backup.created_by_name,
        )

    def update(self, backup: BackupFile) -> None:
        BackupFileModel.objects.filter(pk=backup.id).update(
            backup_type=backup.backup_type.value,
            integrity_status=backup.integrity_status.value,
            last_verified_at=backup.last_verified_at,
        )

    def delete(self, backup_id: UUID) -> None:
        BackupFileModel.objects.filter(pk=backup_id).delete()

    def get(self, backup_id: UUID) -> BackupFile | None:
        model = BackupFileModel.objects.filter(pk=backup_id).first()
        return _to_domain(model) if model else None

    def all(self) -> list[BackupFile]:
        return [_to_domain(m) for m in BackupFileModel.objects.order_by("created_at")]

    def latest_full(self) -> BackupFile | None:
        model = (
            BackupFileModel.objects.filter(kind=BackupFileModel.Kind.FULL)
            .order_by("-created_at")
            .first()
        )
        return _to_domain(model) if model else None

    def latest(self) -> BackupFile | None:
        model = BackupFileModel.objects.order_by("-created_at").first()
        return _to_domain(model) if model else None

    def search(self, search: BackupSearch, page_request: PageRequest) -> Page[BackupFile]:
        queryset = BackupFileModel.objects.all()
        if search.created_from:
            queryset = queryset.filter(created_at__gte=search.created_from)
        if search.created_to:
            queryset = queryset.filter(created_at__lt=search.created_to)
        if search.min_size_bytes is not None:
            queryset = queryset.filter(size_bytes__gte=search.min_size_bytes)
        if search.max_size_bytes is not None:
            queryset = queryset.filter(size_bytes__lte=search.max_size_bytes)
        if search.backup_type:
            queryset = queryset.filter(backup_type=search.backup_type)
        if search.integrity_status:
            queryset = queryset.filter(integrity_status=search.integrity_status)
        total = queryset.count()
        start = page_request.offset
        models = queryset.order_by("-created_at")[start : start + page_request.size]
        return Page([_to_domain(m) for m in models], total, page_request)


class CacheFailedRuns(FailedRuns):
    """In Redis, two days per 18:00 slot (enough: each slot is replaced by the next one)."""

    TTL_SECONDS = 2 * 24 * 3600

    @staticmethod
    def _key(slot: datetime) -> str:
        return f"backups:failed:{slot.isoformat()}"

    def count(self, slot: datetime) -> int:
        return int(cache.get(self._key(slot), 0))

    def record(self, slot: datetime) -> int:
        key = self._key(slot)
        cache.add(key, 0, self.TTL_SECONDS)
        return cache.incr(key)


class AdministratorsAsRecipients(AlertRecipients):
    """Asks the user accounts module through its inbound port."""

    def __init__(self, directory: AdministratorDirectory) -> None:
        self._directory = directory

    def administrator_emails(self) -> list[str]:
        return self._directory.administrator_emails()


_RESTORE_FIELDS = (
    "backup_id",
    "backup_file_name",
    "requested_by_id",
    "requested_by_name",
    "requested_by_role",
    "verification_success",
    "verification_message",
    "failure_detail",
    "started_at",
    "verified_at",
    "confirmed_at",
    "finished_at",
    "with_safety_backup",
    "safety_backup_file_name",
)


def _restore_to_domain(model: RestoreProcessModel) -> RestoreProcess:
    return RestoreProcess(
        id=model.id,
        status=RestoreStatus(model.status),
        **{name: getattr(model, name) for name in _RESTORE_FIELDS},
    )


def _restore_fields(process: RestoreProcess) -> dict:
    return {
        "status": process.status.value,
        **{name: getattr(process, name) for name in _RESTORE_FIELDS},
    }


class DjangoRestoreRepository(RestoreRepository):
    def add(self, process: RestoreProcess) -> None:
        RestoreProcessModel.objects.create(id=process.id, **_restore_fields(process))

    def update(self, process: RestoreProcess) -> None:
        RestoreProcessModel.objects.filter(pk=process.id).update(**_restore_fields(process))

    def get(self, process_id: UUID) -> RestoreProcess | None:
        model = RestoreProcessModel.objects.filter(pk=process_id).first()
        return _restore_to_domain(model) if model else None

    def active(self) -> RestoreProcess | None:
        model = (
            RestoreProcessModel.objects.filter(status__in=[s.value for s in ACTIVE_STATUSES])
            .order_by("-started_at")
            .first()
        )
        return _restore_to_domain(model) if model else None

    def latest(self, limit: int) -> list[RestoreProcess]:
        models = RestoreProcessModel.objects.order_by("-started_at")[:limit]
        return [_restore_to_domain(m) for m in models]
