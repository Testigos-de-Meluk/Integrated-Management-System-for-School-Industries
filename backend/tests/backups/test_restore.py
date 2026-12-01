"""Guided restore (step 6b): domain rules, the use cases with fakes, the sandbox with the real
tools, the maintenance mode and the API. The production swap itself is exercised by hand in the
development environment (it renames whole databases, which the test database cannot allow)."""

from datetime import timedelta
from uuid import uuid4

import pytest

from modules.backups.application.restore_service import RestoreService
from modules.backups.domain.restore import (
    FAILED_MESSAGE,
    VERIFIED_MESSAGE,
    RestoreNotAllowed,
    RestoreProcess,
    RestoreStatus,
    VerificationExpired,
)
from modules.backups.infrastructure.adapters.restore_tools import TemporaryDatabaseSandbox
from modules.backups.infrastructure.adapters.tools import PgDumpDumper
from modules.backups.ports.outbound.ports import (
    BackupToolError,
    DatabaseRestorer,
    MaintenanceMode,
    RestoreJobs,
    RestoreRepository,
    SandboxDatabase,
    SandboxReport,
    SessionCloser,
)
from modules.shared_kernel.domain.audit import AuditAction, OperationResult
from modules.shared_kernel.domain.exceptions import PermissionDeniedError, ValidationError
from modules.shared_kernel.domain.security import Actor, RoleType
from modules.shared_kernel.infrastructure import maintenance

from ..shared_fakes import SpyAuditLogger
from .test_domain import bogota
from .test_service import ADMIN, env  # noqa: F401 (fixture)

NOW = bogota(2026, 11, 28, 10)


def new_process() -> RestoreProcess:
    return RestoreProcess(uuid4(), "IMSI-respaldo.enc", uuid4(), "Ana", "ADMIN", NOW)


# --- Domain ------------------------------------------------------------------------------------


def test_cycle_and_confirmation_rules():
    process = new_process()
    with pytest.raises(RestoreNotAllowed):
        process.confirm("RESTAURAR", True, NOW)  # not verified yet
    process.record_verification(True, "", NOW)
    assert process.status is RestoreStatus.VERIFIED
    assert process.verification_message == VERIFIED_MESSAGE
    with pytest.raises(ValidationError):
        process.confirm("restaura", True, NOW)
    with pytest.raises(VerificationExpired):
        process.confirm("RESTAURAR", True, NOW + timedelta(minutes=31))
    process.confirm(" RESTAURAR ", False, NOW + timedelta(minutes=29))
    assert process.status is RestoreStatus.CONFIRMED and process.with_safety_backup is False
    with pytest.raises(RestoreNotAllowed):
        process.cancel(NOW)  # too late: it is running


def test_failed_verification_ends_the_process():
    process = new_process()
    process.record_verification(False, "falta una tabla", NOW)
    assert process.status is RestoreStatus.VERIFICATION_FAILED
    assert process.verification_message == FAILED_MESSAGE and process.finished_at == NOW
    assert not process.is_active


# --- Use cases with fakes ----------------------------------------------------------------------


class MemoryProcesses(RestoreRepository):
    def __init__(self):
        self.items = {}

    def add(self, process):
        self.items[process.id] = process

    def update(self, process):
        self.items[process.id] = process

    def get(self, process_id):
        return self.items.get(process_id)

    def active(self):
        return next((p for p in self.items.values() if p.is_active), None)

    def latest(self, limit):
        return sorted(self.items.values(), key=lambda p: p.started_at, reverse=True)[:limit]


class Sandbox(SandboxDatabase):
    def __init__(self):
        self.report = SandboxReport(True, "")
        self.dumps = []

    def test(self, dump):
        self.dumps.append(dump)
        return self.report


class Restorer(DatabaseRestorer):
    def __init__(self):
        self.restored = []
        self.fail = False

    def restore(self, dump):
        if self.fail:
            raise BackupToolError("el respaldo no se pudo cargar (error de prueba).")
        self.restored.append(dump)


class Maintenance(MaintenanceMode):
    def __init__(self):
        self.on = False
        self.history = []

    def start(self):
        self.on = True
        self.history.append("start")

    def end(self):
        self.on = False
        self.history.append("end")

    def is_on(self):
        return self.on


class Sessions(SessionCloser):
    def __init__(self):
        self.closed = 0

    def close_all_sessions(self):
        self.closed += 1


class Jobs(RestoreJobs):
    def __init__(self):
        self.verify, self.restore = [], []

    def verify_later(self, process_id):
        self.verify.append(process_id)

    def restore_later(self, process_id):
        self.restore.append(process_id)


@pytest.fixture
def restore(env):  # noqa: F811
    parts = {
        "processes": MemoryProcesses(),
        "sandbox": Sandbox(),
        "restorer": Restorer(),
        "maintenance": Maintenance(),
        "sessions": Sessions(),
        "jobs": Jobs(),
        "audit_logger": SpyAuditLogger(),
    }
    service = RestoreService(
        **parts,
        backups=env["repository"],
        backup_service=env["service"],
        clock=env["clock"],
    )
    backup = env["service"].backup_now(ADMIN).backup
    return {**parts, **{"env": env, "service": service, "backup": backup}}


def verified(restore) -> str:
    view = restore["service"].start(ADMIN, restore["backup"].id)
    restore["service"].run_verification(view.id)
    return view.id


def test_start_runs_the_sandbox_in_the_background_with_the_rebuilt_dump(restore):
    view = restore["service"].start(ADMIN, restore["backup"].id)
    assert view.status == "VERIFYING" and restore["jobs"].verify == [view.id]

    restore["service"].run_verification(view.id)

    result = restore["service"].get(ADMIN, view.id)
    assert result.status == "VERIFIED" and result.can_confirm and result.can_cancel
    assert restore["sandbox"].dumps[0].startswith(b"-- dump")  # decrypted, decompressed SQL


def test_only_one_restore_at_a_time_and_cancel_keeps_production(restore):
    process_id = verified(restore)
    with pytest.raises(RestoreNotAllowed):
        restore["service"].start(ADMIN, restore["backup"].id)
    assert restore["service"].cancel(ADMIN, process_id).status == "CANCELLED"
    assert restore["restorer"].restored == [] and restore["service"].start(
        ADMIN, restore["backup"].id
    )


def test_failed_sandbox_and_corrupted_backup_end_in_verification_failed(restore):
    restore["sandbox"].report = SandboxReport(False, "falta la tabla app_user.")
    first = verified(restore)
    assert restore["service"].get(ADMIN, first).failure_detail == "falta la tabla app_user."

    restore["env"]["storage"].files[restore["backup"].file_name] = b"altered"
    second = verified(restore)
    result = restore["service"].get(ADMIN, second)
    assert result.status == "VERIFICATION_FAILED" and "corrupto" in result.failure_detail


def test_confirmed_restore_with_safety_backup(restore):
    process_id = verified(restore)
    parts = restore["env"]
    parts["clock"].now += timedelta(minutes=5)

    view = restore["service"].confirm(ADMIN, process_id, "RESTAURAR", True)
    assert view.status == "CONFIRMED" and restore["jobs"].restore == [process_id]
    restore["service"].run_restore(process_id)

    result = restore["service"].get(ADMIN, process_id)
    assert result.status == "COMPLETED" and result.safety_backup_file_name
    assert len(restore["restorer"].restored) == 1
    assert restore["maintenance"].history == ["start", "end"] and not restore["maintenance"].on
    assert restore["sessions"].closed == 1
    assert len(parts["repository"].all()) == 2  # the backup + the one of the state before
    restored = [r for r in restore["audit_logger"].records if r.action is AuditAction.RESTORED]
    assert restored[-1].result is OperationResult.SUCCESS
    assert parts["notifier"].sent[-1].subject.startswith("Sistema restaurado")


def test_failed_restore_leaves_everything_as_it_was_and_tells_the_admins(restore):
    process_id = verified(restore)
    restore["service"].confirm(ADMIN, process_id, "RESTAURAR", False)
    restore["restorer"].fail = True

    restore["service"].run_restore(process_id)

    result = restore["service"].get(ADMIN, process_id)
    assert result.status == "FAILED" and "no se pudo cargar" in result.failure_detail
    assert not restore["maintenance"].on and restore["sessions"].closed == 0
    assert restore["env"]["notifier"].sent[-1].subject == "Restauración fallida"


def test_operator_cannot_restore(restore):
    operator = Actor.for_role(RoleType.OPERATOR, user_id=uuid4())
    with pytest.raises(PermissionDeniedError):
        restore["service"].start(operator, restore["backup"].id)


# --- Real tools: the isolated database ---------------------------------------------------------


@pytest.mark.django_db
def test_sandbox_loads_a_real_dump_and_rejects_garbage():
    dump = PgDumpDumper().dump()
    sandbox = TemporaryDatabaseSandbox()

    assert sandbox.test(dump) == SandboxReport(True, "")
    report = sandbox.test(b"CREATE TABLE broken (;\n")
    assert not report.ok and "no se pudo cargar" in report.detail
    future = b"INSERT INTO public.django_migrations (app, name, applied) VALUES ('x', '9', now());"
    newer = dump + b"\n" + future + b"\n"
    report = sandbox.test(newer)
    assert not report.ok and "versión más nueva" in report.detail


# --- Maintenance mode and API ------------------------------------------------------------------


@pytest.mark.django_db
def test_maintenance_mode_answers_503_except_the_restore_progress(logged_in_client):
    admin = logged_in_client(RoleType.ADMIN)
    maintenance.start()
    try:
        blocked = admin.get("/api/backups/")
        assert blocked.status_code == 503 and blocked.json()["code"] == "MAINTENANCE"
        assert admin.get("/api/backups/restores/").status_code == 200
        assert admin.get("/api/health/").status_code == 200
    finally:
        maintenance.end()
    assert admin.get("/api/backups/").status_code == 200


@pytest.mark.django_db
def test_api_start_confirm_validation(logged_in_client, settings, tmp_path):
    from modules.backups.infrastructure.dependencies import backup_service, restore_service

    settings.BACKUP_DIR = tmp_path
    backup_service.cache_clear()
    restore_service.cache_clear()
    try:
        admin = logged_in_client(RoleType.ADMIN)
        backup = admin.post("/api/backups/").json()
        started = admin.post("/api/backups/restores/", {"backup_id": backup["id"]}, "json")
        assert started.status_code == 201 and started.json()["status"] == "VERIFYING"
        process_id = started.json()["id"]
        # Not verified yet (the task runs after commit): confirming is refused.
        refused = admin.post(
            f"/api/backups/restores/{process_id}/confirm/", {"confirmation": "RESTAURAR"}, "json"
        )
        assert refused.status_code == 409
        assert admin.get("/api/backups/restores/").json()[0]["id"] == process_id
        cancelled = admin.post(f"/api/backups/restores/{process_id}/cancel/")
        assert cancelled.json()["status"] == "CANCELLED"
        operator = logged_in_client(RoleType.OPERATOR)
        assert operator.get("/api/backups/restores/").status_code == 403
    finally:
        backup_service.cache_clear()
        restore_service.cache_clear()


@pytest.mark.django_db
def test_terminate_all_sessions_closes_every_session(logged_in_client):
    from modules.authentication.infrastructure.dependencies import auth_use_cases

    admin = logged_in_client(RoleType.ADMIN)
    assert admin.get("/api/backups/").status_code == 200
    assert auth_use_cases().terminate_all_sessions("SYSTEM_RESTORED") >= 1
    response = admin.get("/api/backups/")
    assert response.status_code == 401 and response.json()["code"] == "SYSTEM_RESTORED"


def test_two_restores_in_the_same_worker_migrate_their_own_database(monkeypatch):
    """Regression: the second restore reused the first one's cached connection, which pointed to
    a database dropped by the first swap (OperationalError)."""
    from django.db import connections

    from modules.backups.infrastructure.adapters import restore_tools

    migrated = []

    def fake_migrate(command, database, **options):
        migrated.append(connections[database].settings_dict["NAME"])

    monkeypatch.setattr(restore_tools, "call_command", fake_migrate)
    restore_tools._migrate("imsi_restore_first")
    restore_tools._migrate("imsi_restore_second")

    assert migrated == ["imsi_restore_first", "imsi_restore_second"]
    assert not [a for a in connections.databases if a.startswith("restore_target")]
