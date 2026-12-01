"""Inbound ports of the Backups module.

* ``BackupInventory``: the "Respaldos" screen (FR-01-08, US 1.10 … US 1.12, US 1.24),
  ``BACKUP_MANAGE``: inventory with filters, "Respaldar ahora", "Verificar" and download.
* ``ScheduledBackups``: Celery Beat (system, no ``Actor``): the daily 18:00 backup (or the one
  missed while the machine was off) and the weekly verification of every backup.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from modules.shared_kernel.domain.exceptions import DomainError
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor

BACKUP_TYPES = ("DAILY", "WEEKLY", "MONTHLY")
INTEGRITY_STATUSES = ("VALID", "CORRUPTED", "NOT_VERIFIED")
BACKUP_KINDS = ("FULL", "DIFFERENTIAL")


@dataclass(frozen=True, slots=True)
class BackupFilters:
    """All optional, combined with AND (US 1.11). Dates are Bogotá calendar days, inclusive."""

    created_from: date | None = None
    created_to: date | None = None
    min_size_mb: float | None = None
    max_size_mb: float | None = None
    backup_type: str | None = None
    integrity_status: str | None = None


@dataclass(frozen=True, slots=True)
class BackupView:
    id: UUID
    file_name: str
    created_at: datetime
    size_mb: float
    backup_type: str
    kind: str
    base_file_name: str | None
    integrity_status: str
    last_verified_at: datetime | None
    created_by_name: str  # "" for the scheduled backup


@dataclass(frozen=True, slots=True)
class BackupContent:
    file_name: str
    content: bytes  # encrypted, exactly as stored (US 1.12.2)


@dataclass(frozen=True, slots=True)
class BackupNowResult:
    """``error`` is returned instead of raised so the failure's audit entry is kept."""

    backup: BackupView | None = None
    error: DomainError | None = None


@dataclass(frozen=True, slots=True)
class DownloadResult:
    """``error`` (corrupted) is returned instead of raised so the new status is kept."""

    content: BackupContent | None = None
    error: DomainError | None = None


class BackupInventory(ABC):
    @abstractmethod
    def list_backups(
        self, actor: Actor, filters: BackupFilters, page_request: PageRequest
    ) -> Page[BackupView]: ...

    @abstractmethod
    def backup_now(self, actor: Actor) -> BackupNowResult:
        """US 1.24: same rules as the scheduled backup."""

    @abstractmethod
    def verify(self, actor: Actor, backup_id: UUID) -> BackupView:
        """Recomputes the SHA-256 of the stored file (US 1.10.3)."""

    @abstractmethod
    def download(self, actor: Actor, backup_id: UUID) -> DownloadResult:
        """Verifies first; a corrupted backup cannot be downloaded (409)."""


@dataclass(frozen=True, slots=True)
class ScheduledRun:
    ran: bool  # False: a backup already covers the last 18:00
    backup_id: UUID | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class VerificationRun:
    verified: int
    corrupted: int


class ScheduledBackups(ABC):
    @abstractmethod
    def run_if_due(self) -> ScheduledRun:
        """Backs up if no backup exists since the last 18:00 (Bogotá): the daily backup, or the
        one missed while the machine was off. Safe to call often."""

    @abstractmethod
    def verify_all(self) -> VerificationRun:
        """Weekly integrity check of every stored backup."""


# --- Restore (FR-01-09, US 1.13, US 1.14; step 6b) --------------------------------------------

RESTORE_STATUSES = (
    "VERIFYING",
    "VERIFIED",
    "VERIFICATION_FAILED",
    "CONFIRMED",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
)


@dataclass(frozen=True, slots=True)
class RestoreView:
    id: UUID
    backup_id: UUID
    backup_file_name: str
    status: str
    verification_message: str
    failure_detail: str
    requested_by_name: str
    started_at: datetime
    verified_at: datetime | None
    verification_expires_at: datetime | None
    finished_at: datetime | None
    with_safety_backup: bool | None
    safety_backup_file_name: str
    can_confirm: bool
    can_cancel: bool


class BackupRestore(ABC):
    """The guided restore, ``BACKUP_RESTORE`` (Administrador and Superadministrador)."""

    @abstractmethod
    def start(self, actor: Actor, backup_id: UUID) -> RestoreView:
        """Starts the isolated test (in the background). 409 if another restore is running."""

    @abstractmethod
    def get(self, actor: Actor, process_id: UUID) -> RestoreView: ...

    @abstractmethod
    def recent(self, actor: Actor) -> list[RestoreView]:
        """The latest restore processes (the screen polls the active one)."""

    @abstractmethod
    def confirm(
        self, actor: Actor, process_id: UUID, confirmation: str, with_safety_backup: bool
    ) -> RestoreView:
        """US 1.14.2: the restore itself runs in the background."""

    @abstractmethod
    def cancel(self, actor: Actor, process_id: UUID) -> RestoreView:
        """US 1.14.3: production stays intact."""


class RestoreRunner(ABC):
    """The background jobs (Celery), no ``Actor``."""

    @abstractmethod
    def run_verification(self, process_id: UUID) -> None: ...

    @abstractmethod
    def run_restore(self, process_id: UUID) -> None: ...


# --- Indicators for the reports module (home dashboard) ---------------------------------------


@dataclass(frozen=True, slots=True)
class BackupStatusView:
    latest_file_name: str | None
    latest_created_at: datetime | None
    latest_integrity: str | None
    corrupted: int


class BackupIndicators(ABC):
    @abstractmethod
    def status(self) -> BackupStatusView:
        """The latest backup and how many stored backups are corrupted. No ``Actor``."""
