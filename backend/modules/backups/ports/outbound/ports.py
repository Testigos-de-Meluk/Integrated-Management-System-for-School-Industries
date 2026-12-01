"""Outbound ports of the Backups module."""

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from modules.backups.domain.backup import BackupFile
from modules.backups.domain.restore import RestoreProcess
from modules.shared_kernel.domain.pagination import Page, PageRequest


class BackupToolError(Exception):
    """A backup tool (dump, diff, encryption, storage) failed; ``str()`` is a Spanish message."""


class DatabaseDumper(ABC):
    @abstractmethod
    def dump(self) -> bytes:
        """The whole database as a plain SQL script (``pg_dump``)."""


class DeltaEncoder(ABC):
    """Binary difference between two dumps (``xdelta3``): the differential backup."""

    @abstractmethod
    def encode(self, base: bytes, target: bytes) -> bytes: ...

    @abstractmethod
    def decode(self, base: bytes, delta: bytes) -> bytes: ...


class BackupCipher(ABC):
    """AES-256-GCM (NFR-01-03). The key never leaves the adapter."""

    @abstractmethod
    def encrypt(self, plain: bytes) -> bytes: ...

    @abstractmethod
    def decrypt(self, encrypted: bytes) -> bytes:
        """Raises ``BackupToolError`` if the key is wrong or the data was altered."""


class BackupStorage(ABC):
    """Where the encrypted files live: a local folder today, a cloud storage could come later."""

    @abstractmethod
    def write(self, name: str, content: bytes) -> str:
        """Stores the file and returns its storage key."""

    @abstractmethod
    def read(self, key: str) -> bytes:
        """Raises ``BackupToolError`` if it cannot be read."""

    @abstractmethod
    def delete(self, key: str) -> None: ...


class BackupLock(ABC):
    @abstractmethod
    def acquire(self) -> AbstractContextManager[bool]:
        """``with lock.acquire() as acquired:`` — ``False`` if another backup is running."""


@dataclass(frozen=True, slots=True)
class BackupSearch:
    created_from: datetime | None = None
    created_to: datetime | None = None  # exclusive
    min_size_bytes: int | None = None
    max_size_bytes: int | None = None
    backup_type: str | None = None
    integrity_status: str | None = None


class BackupRepository(ABC):
    @abstractmethod
    def add(self, backup: BackupFile) -> None: ...

    @abstractmethod
    def update(self, backup: BackupFile) -> None: ...

    @abstractmethod
    def delete(self, backup_id: UUID) -> None: ...

    @abstractmethod
    def get(self, backup_id: UUID) -> BackupFile | None: ...

    @abstractmethod
    def all(self) -> list[BackupFile]:
        """Every stored backup, oldest first."""

    @abstractmethod
    def latest_full(self) -> BackupFile | None: ...

    @abstractmethod
    def latest(self) -> BackupFile | None: ...

    @abstractmethod
    def search(self, search: BackupSearch, page_request: PageRequest) -> Page[BackupFile]:
        """Newest first."""


class AlertRecipients(ABC):
    @abstractmethod
    def administrator_emails(self) -> list[str]:
        """Active Administrador and Superadministrador accounts (US 1.9.1)."""


class FailedRuns(ABC):
    """Failed attempts of the scheduled backup per 18:00 slot (limits retries and emails)."""

    @abstractmethod
    def count(self, slot: datetime) -> int: ...

    @abstractmethod
    def record(self, slot: datetime) -> int:
        """Adds one failure and returns the new count."""


# --- Restore (step 6b) ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SandboxReport:
    ok: bool
    detail: str  # Spanish, shown to the Administrador when it fails


class SandboxDatabase(ABC):
    """FR-01-09: loads a dump into a temporary, isolated database, checks it and drops it."""

    @abstractmethod
    def test(self, dump: bytes) -> SandboxReport: ...


class DatabaseRestorer(ABC):
    @abstractmethod
    def restore(self, dump: bytes) -> None:
        """Replaces the production database with ``dump`` all at once (or leaves it intact and
        raises ``BackupToolError``). The audit log, the backup inventory and the restore
        processes of the current database are kept."""


class MaintenanceMode(ABC):
    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def end(self) -> None: ...

    @abstractmethod
    def is_on(self) -> bool: ...


class SessionCloser(ABC):
    @abstractmethod
    def close_all_sessions(self) -> None:
        """After a restore everybody signs in again (step 6b decision)."""


class RestoreJobs(ABC):
    """Runs the slow parts in the background (Celery)."""

    @abstractmethod
    def verify_later(self, process_id: UUID) -> None: ...

    @abstractmethod
    def restore_later(self, process_id: UUID) -> None: ...


class RestoreRepository(ABC):
    @abstractmethod
    def add(self, process: RestoreProcess) -> None: ...

    @abstractmethod
    def update(self, process: RestoreProcess) -> None: ...

    @abstractmethod
    def get(self, process_id: UUID) -> RestoreProcess | None: ...

    @abstractmethod
    def active(self) -> RestoreProcess | None:
        """The restore process in progress, if any (VERIFYING, VERIFIED or CONFIRMED)."""

    @abstractmethod
    def latest(self, limit: int) -> list[RestoreProcess]:
        """Newest first."""
