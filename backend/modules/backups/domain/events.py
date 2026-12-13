"""Domain events of the Backups module (Observer pattern, NFR-05-01)."""

from dataclasses import dataclass
from datetime import datetime

from modules.shared_kernel.domain.events import DomainEvent


@dataclass(frozen=True, slots=True, kw_only=True)
class ScheduledBackupFailed(DomainEvent):
    """Only the first failure of each scheduled backup: its retries do not repeat the alert."""

    slot: datetime  # the 18:00 that was missed
