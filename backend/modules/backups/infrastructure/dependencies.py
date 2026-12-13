"""Composition root of the Backups module."""

from functools import lru_cache

from django.conf import settings

from modules.authentication.infrastructure.dependencies import auth_use_cases
from modules.backups.application.backup_service import BackupService
from modules.backups.application.observers import AlertAdministrators
from modules.backups.application.restore_service import RestoreService
from modules.backups.ports.inbound.backup_use_cases import (
    BackupIndicators,
    BackupInventory,
    BackupRestore,
    RestoreRunner,
    ScheduledBackups,
)
from modules.shared_kernel.infrastructure.audit.database_audit_logger import DatabaseAuditLogger
from modules.shared_kernel.infrastructure.events.event_manager import EventManager
from modules.shared_kernel.infrastructure.notifications.celery_email_notifier import (
    CeleryEmailNotifier,
)
from modules.user_accounts.infrastructure.dependencies import administrator_directory

from .adapters.restore_tools import (
    AuthSessionCloser,
    CacheMaintenanceMode,
    CeleryRestoreJobs,
    SwapDatabaseRestorer,
    TemporaryDatabaseSandbox,
)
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
    DjangoRestoreRepository,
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
        events=EventManager.get_instance(),
        audit_logger=DatabaseAuditLogger(),
    )


def alert_administrators() -> AlertAdministrators:
    """Observer of ``ScheduledBackupFailed``."""
    return AlertAdministrators(
        AdministratorsAsRecipients(administrator_directory()), CeleryEmailNotifier()
    )


def backup_inventory() -> BackupInventory:
    """The "Respaldos" screen."""
    return backup_service()


def scheduled_backups() -> ScheduledBackups:
    """Celery Beat tasks."""
    return backup_service()


@lru_cache(maxsize=1)
def restore_service() -> RestoreService:
    return RestoreService(
        processes=DjangoRestoreRepository(),
        backups=DjangoBackupRepository(),
        backup_service=backup_service(),
        sandbox=TemporaryDatabaseSandbox(),
        restorer=SwapDatabaseRestorer(),
        maintenance=CacheMaintenanceMode(),
        sessions=AuthSessionCloser(auth_use_cases()),  # inbound port of authentication
        jobs=CeleryRestoreJobs(),
        audit_logger=DatabaseAuditLogger(),
    )


def backup_restore() -> BackupRestore:
    """The restore dialog of the "Respaldos" screen."""
    return restore_service()


def restore_runner() -> RestoreRunner:
    """Celery tasks of the restore."""
    return restore_service()


def backup_indicators() -> BackupIndicators:
    """For the reports module (home dashboard)."""
    return backup_service()
