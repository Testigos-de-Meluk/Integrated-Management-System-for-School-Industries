"""Backup use cases with in-memory fakes (no pg_dump, no files)."""

from contextlib import contextmanager
from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from modules.backups.application.backup_service import MAX_ATTEMPTS_PER_SLOT, BackupService
from modules.backups.application.observers import AlertAdministrators
from modules.backups.domain.backup import BackupKind, IntegrityStatus
from modules.backups.domain.events import ScheduledBackupFailed
from modules.backups.domain.exceptions import BackupInProgress
from modules.backups.ports.inbound.backup_use_cases import BackupFilters
from modules.backups.ports.outbound.ports import (
    AlertRecipients,
    BackupCipher,
    BackupLock,
    BackupRepository,
    BackupStorage,
    BackupToolError,
    DatabaseDumper,
    DeltaEncoder,
    FailedRuns,
)
from modules.shared_kernel.domain.audit import AuditAction, OperationResult
from modules.shared_kernel.domain.exceptions import PermissionDeniedError, ValidationError
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor, RoleType

from ..shared_fakes import SpyAuditLogger, SpyEventPublisher, SpyNotifier
from .test_domain import bogota

ADMIN = Actor.for_role(RoleType.ADMIN, user_id=uuid4(), display_name="Ana Admin")
OPERATOR = Actor.for_role(RoleType.OPERATOR, user_id=uuid4())


class MemoryBackups(BackupRepository):
    def __init__(self):
        self.items = {}

    def add(self, backup):
        self.items[backup.id] = backup

    def update(self, backup):
        self.items[backup.id] = backup

    def delete(self, backup_id):
        del self.items[backup_id]

    def get(self, backup_id):
        return self.items.get(backup_id)

    def all(self):
        return sorted(self.items.values(), key=lambda b: b.created_at)

    def latest_full(self):
        fulls = [b for b in self.all() if b.kind is BackupKind.FULL]
        return fulls[-1] if fulls else None

    def latest(self):
        items = self.all()
        return items[-1] if items else None

    def search(self, search, page_request):
        items = list(reversed(self.all()))
        if search.backup_type:
            items = [b for b in items if b.backup_type.value == search.backup_type]
        return Page(items, len(items), page_request)


class Dumper(DatabaseDumper):
    def __init__(self):
        self.calls = 0
        self.fail = False

    def dump(self):
        if self.fail:
            raise BackupToolError("pg_dump falló (sin conexión).")
        self.calls += 1
        return b"-- dump " + str(self.calls).encode() * 50


class Delta(DeltaEncoder):
    def encode(self, base, target):
        return b"DELTA:" + target

    def decode(self, base, delta):
        return delta.removeprefix(b"DELTA:")


class Cipher(BackupCipher):
    def encrypt(self, plain):
        return b"ENC:" + plain

    def decrypt(self, encrypted):
        return encrypted.removeprefix(b"ENC:")


class Storage(BackupStorage):
    def __init__(self):
        self.files = {}

    def write(self, name, content):
        self.files[name] = content
        return name

    def read(self, key):
        if key not in self.files:
            raise BackupToolError("no se pudo leer el archivo del respaldo.")
        return self.files[key]

    def delete(self, key):
        self.files.pop(key, None)


class Lock(BackupLock):
    def __init__(self):
        self.free = True

    @contextmanager
    def acquire(self):
        yield self.free


class Failures(FailedRuns):
    def __init__(self):
        self.counts = {}

    def count(self, slot):
        return self.counts.get(slot, 0)

    def record(self, slot):
        self.counts[slot] = self.count(slot) + 1
        return self.counts[slot]


class Recipients(AlertRecipients):
    def administrator_emails(self):
        return ["admin@empresa.com"]


class Clock:
    def __init__(self, now: datetime):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def env():
    clock = Clock(bogota(2026, 11, 2, 18, 0))
    parts = {
        "repository": MemoryBackups(),
        "dumper": Dumper(),
        "encoder": Delta(),
        "cipher": Cipher(),
        "storage": Storage(),
        "lock": Lock(),
        "failed_runs": Failures(),
        "recipients": Recipients(),
        "notifier": SpyNotifier(),
        "audit_logger": SpyAuditLogger(),
    }
    alert = AlertAdministrators(parts["recipients"], parts["notifier"])
    parts["events"] = SpyEventPublisher({ScheduledBackupFailed: alert})
    service = BackupService(**parts, clock=clock)
    return {**parts, "service": service, "clock": clock}


def test_first_backup_is_full_then_differential_against_it(env):
    service, clock = env["service"], env["clock"]
    first = service.backup_now(ADMIN).backup
    clock.now += timedelta(days=1)
    second = service.backup_now(ADMIN).backup

    assert first.kind == "FULL" and first.integrity_status == "VALID"
    assert second.kind == "DIFFERENTIAL" and second.base_file_name == first.file_name
    assert second.created_by_name == "Ana Admin"
    stored = env["storage"].files[second.file_name]
    assert stored.startswith(b"ENC:DELTA:")  # encrypted difference, not a whole dump
    actions = [r.action for r in env["audit_logger"].records]
    assert actions.count(AuditAction.BACKUP) == 2


def test_a_new_month_starts_with_a_full_backup(env):
    service, clock = env["service"], env["clock"]
    service.backup_now(ADMIN)
    clock.now = bogota(2026, 12, 1, 18)
    assert service.backup_now(ADMIN).backup.kind == "FULL"


def test_a_corrupted_base_forces_a_new_full_backup(env):
    service, clock = env["service"], env["clock"]
    first = service.backup_now(ADMIN).backup
    env["storage"].files[first.file_name] = b"altered"
    clock.now += timedelta(hours=1)

    assert service.backup_now(ADMIN).backup.kind == "FULL"
    assert env["repository"].get(first.id).integrity_status is IntegrityStatus.CORRUPTED
    assert env["notifier"].sent[0].subject.startswith("Respaldo corrupto")


def test_scheduled_backup_runs_once_per_6_pm_and_catches_up(env):
    service, clock = env["service"], env["clock"]
    clock.now = bogota(2026, 11, 3, 8, 0)  # machine turned on next morning: yesterday's is due
    assert service.run_if_due().ran
    assert not service.run_if_due().ran  # already covered
    clock.now = bogota(2026, 11, 3, 18, 0)
    assert service.run_if_due().ran


def test_failed_scheduled_backup_is_audited_emailed_once_and_retried_a_few_times(env):
    service = env["service"]
    env["dumper"].fail = True

    results = [service.run_if_due() for _ in range(MAX_ATTEMPTS_PER_SLOT + 2)]

    assert [r.ran for r in results] == [True] * MAX_ATTEMPTS_PER_SLOT + [False, False]
    assert [type(e) for e in env["events"].events] == [ScheduledBackupFailed]  # once
    assert len(env["notifier"].sent) == 1
    email = env["notifier"].sent[0]
    assert email.subject == "Fallo en la ejecución del respaldo automático del 02/11/2026"
    assert email.to == ("admin@empresa.com",)
    failures = [r for r in env["audit_logger"].records if r.result is OperationResult.FAILURE]
    assert len(failures) == MAX_ATTEMPTS_PER_SLOT
    assert env["repository"].all() == []  # a failed backup is not in the inventory


def test_manual_failure_is_returned_not_emailed(env):
    env["dumper"].fail = True
    result = env["service"].backup_now(ADMIN)
    assert result.backup is None and result.error.code == "BACKUP_FAILED"
    assert "pg_dump" in result.error.message and env["notifier"].sent == []


def test_only_one_backup_at_a_time(env):
    env["lock"].free = False
    with pytest.raises(BackupInProgress):
        env["service"].backup_now(ADMIN)
    assert not env["service"].run_if_due().ran


def test_verify_and_download_detect_a_corrupted_file(env):
    service = env["service"]
    created = service.backup_now(ADMIN).backup
    assert service.verify(ADMIN, created.id).integrity_status == "VALID"
    assert service.download(ADMIN, created.id).content.content.startswith(b"ENC:")

    env["storage"].files[created.file_name] += b"x"
    result = service.download(ADMIN, created.id)

    assert result.error.code == "BACKUP_CORRUPTED"
    assert service.verify(ADMIN, created.id).integrity_status == "CORRUPTED"
    assert len(env["notifier"].sent) == 1  # told once
    assert service.verify_all().corrupted == 1


def test_retention_purges_old_backups_but_keeps_needed_bases(env):
    service, clock = env["service"], env["clock"]
    for day in range(40):
        clock.now = bogota(2026, 11, 2, 18) + timedelta(days=day)
        service.run_if_due()

    stored = env["repository"].all()
    assert len(stored) < 40
    assert set(env["storage"].files) == {b.file_name for b in stored}
    ids = {b.id for b in stored}
    assert all(b.base_backup_id in ids for b in stored if b.base_backup_id)
    assert any(r.action is AuditAction.DELETED for r in env["audit_logger"].records)


def test_permissions_and_filter_validation(env):
    service = env["service"]
    with pytest.raises(PermissionDeniedError):
        service.backup_now(OPERATOR)
    with pytest.raises(PermissionDeniedError):
        service.list_backups(OPERATOR, BackupFilters(), PageRequest())
    with pytest.raises(ValidationError):
        service.list_backups(ADMIN, BackupFilters(min_size_mb=5, max_size_mb=1), PageRequest())
