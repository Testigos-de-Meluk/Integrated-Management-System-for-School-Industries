"""Backup rules without a database: full vs differential, the 18:00 slot and the retention plan."""

from datetime import UTC, datetime, timedelta

from modules.backups.domain.backup import (
    BackupFile,
    BackupKind,
    BackupType,
    IntegrityStatus,
    backup_file_name,
    last_due_slot,
    needs_full_backup,
    plan_retention,
)
from modules.shared_kernel.domain.document_numbers import BUSINESS_TIMEZONE


def bogota(*args) -> datetime:
    return datetime(*args, tzinfo=BUSINESS_TIMEZONE)


def backup(created_at: datetime, kind=BackupKind.DIFFERENTIAL, base=None) -> BackupFile:
    return BackupFile(
        file_name=backup_file_name(created_at, kind),
        created_at=created_at,
        kind=kind,
        size_bytes=100,
        sha256="x",
        storage_key="k",
        base_backup_id=base.id if base else None,
    )


def test_file_name_uses_bogota_time_and_kind():
    moment = datetime(2026, 11, 28, 23, 0, 5, tzinfo=UTC)  # 18:00:05 in Bogotá
    assert backup_file_name(moment, BackupKind.FULL) == "IMSI-respaldo-20261128-180005-completo.enc"
    assert backup_file_name(moment, BackupKind.DIFFERENTIAL).endswith("-diferencial.enc")


def test_full_backup_once_a_month_or_when_the_base_is_missing_or_corrupted():
    base = backup(bogota(2026, 11, 1, 18), BackupKind.FULL)
    assert needs_full_backup(None, bogota(2026, 11, 2, 18))
    assert not needs_full_backup(base, bogota(2026, 11, 30, 18))
    assert needs_full_backup(base, bogota(2026, 12, 1, 18))  # first backup of a new month
    base.integrity_status = IntegrityStatus.CORRUPTED
    assert needs_full_backup(base, bogota(2026, 11, 2, 18))


def test_last_due_slot_is_the_most_recent_6_pm_in_bogota():
    assert last_due_slot(bogota(2026, 11, 28, 18, 0)) == bogota(2026, 11, 28, 18, 0)
    assert last_due_slot(bogota(2026, 11, 28, 17, 59)) == bogota(2026, 11, 27, 18, 0)
    # A machine turned on the next morning still owes yesterday's backup.
    assert last_due_slot(bogota(2026, 11, 29, 8, 0)) == bogota(2026, 11, 28, 18, 0)


def test_verification_reports_only_the_first_corruption():
    item = backup(bogota(2026, 11, 1, 18))
    now = bogota(2026, 11, 2, 18)
    assert item.record_verification(None, now)  # newly corrupted: tell someone
    assert not item.record_verification(None, now)  # still corrupted: already told
    assert not item.record_verification("x", now) and item.integrity_status is IntegrityStatus.VALID


def test_retention_keeps_7_daily_4_weekly_12_monthly():
    now = bogota(2026, 11, 28, 18, 30)
    start = bogota(2025, 9, 1, 18)
    backups = [backup(start + timedelta(days=i)) for i in range((now - start).days + 1)]

    plan = plan_retention(backups, now)

    kept = {b.created_at.date(): plan.types[b.id] for b in backups if b.id in plan.types}
    daily = [d for d, t in kept.items() if t is BackupType.DAILY]
    assert len([d for d in kept if (now.date() - d).days < 7]) == 7  # every day of the last week
    assert len(daily) <= 7
    # Last of each month: 12 months, Dec 2025 … Nov 2026 (the current month's latest so far).
    monthly = sorted(d for d, t in kept.items() if t is BackupType.MONTHLY)
    assert len(monthly) == 12 and monthly[0].month == 12 and monthly[-1] == now.date()
    assert len([t for t in kept.values() if t is BackupType.WEEKLY]) <= 4
    assert len(plan.to_delete) == len(backups) - len(kept)
    oldest_kept = min(b.created_at for b in backups if b.id in plan.types)
    assert oldest_kept >= bogota(2025, 12, 1)  # nothing from before the 12-month window


def test_retention_never_deletes_the_base_of_a_kept_differential():
    now = bogota(2026, 11, 28, 18)
    old_base = backup(bogota(2024, 1, 1, 18), BackupKind.FULL)
    differential = backup(now, base=old_base)

    plan = plan_retention([old_base, differential], now)

    assert old_base.id in plan.types and plan.to_delete == ()
