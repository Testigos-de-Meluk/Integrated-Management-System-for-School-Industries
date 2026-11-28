"""Backup files and their retention (FR-01-07, FR-01-08 as corrected in step 6a).

* Only the PostgreSQL database is backed up. The **first backup of each month (Bogotá time) is
  full**; the others are **differential**: they store only the difference against that full base.
* Every backup is created as DAILY. The retention plan decides what to keep: every backup of the
  last 7 days (DAILY), the last backup of each of the last 4 weeks (WEEKLY) and the last backup of
  each of the last 12 months (MONTHLY). A full backup that a kept differential needs is never
  deleted, whatever its age.
* Integrity: SHA-256 of the encrypted file as stored, compared with the one taken when it was made.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from modules.shared_kernel.domain.document_numbers import BUSINESS_TIMEZONE

DAILY_DAYS = 7
WEEKLY_COPIES = 4
MONTHLY_COPIES = 12
SCHEDULED_TIME = time(18, 0)  # FR-01-07: end of the workday, Bogotá


class BackupKind(StrEnum):
    FULL = "FULL"  # "Completo"
    DIFFERENTIAL = "DIFFERENTIAL"  # "Diferencial"


class BackupType(StrEnum):
    DAILY = "DAILY"  # "Diario"
    WEEKLY = "WEEKLY"  # "Semanal"
    MONTHLY = "MONTHLY"  # "Mensual"


class IntegrityStatus(StrEnum):
    VALID = "VALID"  # "Íntegro"
    CORRUPTED = "CORRUPTED"  # "Corrupto"
    NOT_VERIFIED = "NOT_VERIFIED"  # "Sin verificar"


def local(moment: datetime) -> datetime:
    return moment.astimezone(BUSINESS_TIMEZONE)


def backup_file_name(created_at: datetime, kind: BackupKind) -> str:
    """``IMSI-respaldo-YYYYMMDD-HHMMSS-completo.enc`` / ``…-diferencial.enc`` (Bogotá time)."""
    suffix = "completo" if kind is BackupKind.FULL else "diferencial"
    return f"IMSI-respaldo-{local(created_at):%Y%m%d-%H%M%S}-{suffix}.enc"


def last_due_slot(now: datetime) -> datetime:
    """The most recent 18:00 (Bogotá) at or before ``now``: a backup made after it covers it."""
    today = local(now).date()
    slot = datetime.combine(today, SCHEDULED_TIME, tzinfo=BUSINESS_TIMEZONE)
    return slot if local(now) >= slot else slot - timedelta(days=1)


@dataclass(eq=False, slots=True)
class BackupFile:
    file_name: str
    created_at: datetime
    kind: BackupKind
    size_bytes: int
    sha256: str
    storage_key: str  # where the storage adapter keeps it (a path inside the backup folder)
    base_backup_id: UUID | None = None  # the FULL backup a DIFFERENTIAL depends on
    backup_type: BackupType = BackupType.DAILY
    integrity_status: IntegrityStatus = IntegrityStatus.NOT_VERIFIED
    last_verified_at: datetime | None = None
    created_by_id: UUID | None = None  # None: the scheduled backup
    created_by_name: str = ""
    id: UUID = field(default_factory=uuid4)

    @property
    def size_mb(self) -> float:
        return round(self.size_bytes / (1024 * 1024), 3)

    def record_verification(self, actual_sha256: str | None, now: datetime) -> bool:
        """``actual_sha256`` is ``None`` if the file could not be read. Returns ``True`` if the
        status changed from not corrupted to corrupted (someone must be told)."""
        was_corrupted = self.integrity_status is IntegrityStatus.CORRUPTED
        valid = actual_sha256 is not None and actual_sha256 == self.sha256
        self.integrity_status = IntegrityStatus.VALID if valid else IntegrityStatus.CORRUPTED
        self.last_verified_at = now
        return not valid and not was_corrupted


def needs_full_backup(latest_full: BackupFile | None, now: datetime) -> bool:
    """Full if there is no usable base yet or if the base belongs to an earlier month."""
    if latest_full is None or latest_full.integrity_status is IntegrityStatus.CORRUPTED:
        return True
    base, current = local(latest_full.created_at), local(now)
    return (base.year, base.month) != (current.year, current.month)


@dataclass(frozen=True, slots=True)
class RetentionPlan:
    types: dict[UUID, BackupType]  # the type of every backup that is kept
    to_delete: tuple[UUID, ...]


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def plan_retention(backups: list[BackupFile], now: datetime) -> RetentionPlan:
    """What to keep and how to label it (US 1.8). ``backups`` are the stored, valid-or-not ones."""
    ordered = sorted(backups, key=lambda b: b.created_at)
    today = local(now).date()

    daily = {b.id for b in ordered if (today - local(b.created_at).date()).days < DAILY_DAYS}

    last_of_week: dict[date, BackupFile] = {}
    last_of_month: dict[tuple[int, int], BackupFile] = {}
    for backup in ordered:  # oldest first: the last assignment wins
        day = local(backup.created_at).date()
        last_of_week[_week_start(day)] = backup
        last_of_month[(day.year, day.month)] = backup
    recent_weeks = sorted(last_of_week)[-WEEKLY_COPIES:]
    weekly = {
        last_of_week[w].id
        for w in recent_weeks
        if (_week_start(today) - w).days < WEEKLY_COPIES * 7
    }
    months = sorted(last_of_month)[-MONTHLY_COPIES:]
    monthly = {
        last_of_month[m].id
        for m in months
        if (today.year - m[0]) * 12 + (today.month - m[1]) < MONTHLY_COPIES
    }

    types: dict[UUID, BackupType] = {}
    for backup in ordered:
        if backup.id in monthly:
            types[backup.id] = BackupType.MONTHLY
        elif backup.id in weekly:
            types[backup.id] = BackupType.WEEKLY
        elif backup.id in daily:
            types[backup.id] = BackupType.DAILY

    # A kept differential needs its full base, even if the base is too old to be kept by itself.
    by_id = {b.id: b for b in ordered}
    for backup_id in list(types):
        base_id = by_id[backup_id].base_backup_id
        if base_id is not None and base_id in by_id and base_id not in types:
            types[base_id] = by_id[base_id].backup_type
    to_delete = tuple(b.id for b in ordered if b.id not in types)
    return RetentionPlan(types, to_delete)
