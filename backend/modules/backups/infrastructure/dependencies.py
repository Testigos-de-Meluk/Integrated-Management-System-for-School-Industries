"""Composition root of the Backups module."""

from functools import lru_cache

from django.conf import settings

from modules.backups.application.backup_service import BackupService
from modules.backups.ports.inbound.backup_use_cases import BackupInventory, ScheduledBackups
from modules.shared_kernel.infrastructure.audit.database_audit_logger import DatabaseAuditLogger
from modules.shared_kernel.infrastructure.notifications.celery_email_notifier import (
    CeleryEmailNotifier,
)
from modules.user_accounts.infrastructure.dependencies import administrator_directory

from .adapters.tools import (
    AesGcmCipher,
    LocalFolderStorage,
    PgDumpDumper,
    PostgresAdvisoryLock,
    Xdelta3Encoder,
    encryption_key,
)
from .persistence.repositories import (
    AdministratorsAsRecipients,
    CacheFailedRuns,
    DjangoBackupRepository,
)


@lru_cache(maxsize=1)
def backup_service() -> BackupService:
    return BackupService(
        repository=DjangoBackupRepository(),
        dumper=PgDumpDumper(),
        encoder=Xdelta3Encoder(),
        cipher=AesGcmCipher(encryption_key(settings.BACKUP_ENCRYPTION_KEY, settings.SECRET_KEY)),
        storage=LocalFolderStorage(settings.BACKUP_DIR),
        lock=PostgresAdvisoryLock(),
        failed_runs=CacheFailedRuns(),
        recipients=AdministratorsAsRecipients(administrator_directory()),
        notifier=CeleryEmailNotifier(),
        audit_logger=DatabaseAuditLogger(),
    )


def backup_inventory() -> BackupInventory:
    """The "Respaldos" screen."""
    return backup_service()


def scheduled_backups() -> ScheduledBackups:
    """Celery Beat tasks."""
    return backup_service()
