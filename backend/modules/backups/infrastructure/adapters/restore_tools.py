"""Adapters of the restore (step 6b): the isolated test database and the swap of production.

Both work with whole PostgreSQL databases on the same server, through a separate autocommit
connection to the ``postgres`` maintenance database (CREATE / DROP / RENAME DATABASE cannot run
inside a transaction). The application role needs CREATEDB (in development it is the owner and
superuser; see the database-roles pending item before any real deployment).

Restoring production:

1. The dump is loaded into a NEW database (one transaction, stops at the first error) and
   migrated to the current version of IMSI.
2. The rows that must survive are copied from production into it: the audit log (insert-only:
   only the rows missing in the backup are added), the backup inventory and the restore
   processes (replaced by the current ones).
3. Production stops accepting connections, the other connections are closed and the two databases
   swap names. The old one is dropped afterwards. Until step 3 production is untouched; if the
   swap fails half-way it is renamed back.
"""

import os
import secrets
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from django.core.management import call_command
from django.db import connections
from django.db.migrations.loader import MigrationLoader
from psycopg import sql

from modules.backups.ports.outbound.ports import (
    BackupToolError,
    DatabaseRestorer,
    MaintenanceMode,
    RestoreJobs,
    SandboxDatabase,
    SandboxReport,
    SessionCloser,
)
from modules.shared_kernel.infrastructure import maintenance

from .tools import TOOL_TIMEOUT_SECONDS

#: Rows kept from the current database: (table, key column, mode).
PRESERVED_TABLES = (
    ("audit_entry", "id", "add_missing"),
    ("backup_file", "id", "replace"),
    ("restore_process", "id", "replace"),
)
SWAP_ATTEMPTS = 5


def _settings() -> dict:
    return connections["default"].settings_dict


@contextmanager
def _admin_connection() -> Iterator[psycopg.Connection]:
    db = _settings()
    with psycopg.connect(
        host=db.get("HOST") or "localhost",
        port=db.get("PORT") or 5432,
        user=db.get("USER"),
        password=db.get("PASSWORD"),
        dbname="postgres",
        autocommit=True,
    ) as conn:
        yield conn


def _connect(dbname: str) -> psycopg.Connection:
    db = _settings()
    return psycopg.connect(
        host=db.get("HOST") or "localhost",
        port=db.get("PORT") or 5432,
        user=db.get("USER"),
        password=db.get("PASSWORD"),
        dbname=dbname,
    )


def _create(name: str) -> None:
    with _admin_connection() as conn:
        conn.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))


def _drop(name: str) -> None:
    with _admin_connection() as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
        )


def _load(name: str, dump: bytes) -> None:
    """Runs the plain SQL dump with psql: one transaction, stops at the first error."""
    db = _settings()
    try:
        result = subprocess.run(  # noqa: S603 - fixed command, no shell
            [
                "psql",
                "--host", db.get("HOST") or "localhost",
                "--port", str(db.get("PORT") or 5432),
                "--username", db.get("USER") or "",
                "--dbname", name,
                "--no-psqlrc",
                "--quiet",
                "--single-transaction",
                "--set", "ON_ERROR_STOP=1",
            ],
            input=dump,
            capture_output=True,
            timeout=TOOL_TIMEOUT_SECONDS,
            env={**os.environ, "PGPASSWORD": db.get("PASSWORD") or ""},
            check=False,
        )  # fmt: skip
    except FileNotFoundError as error:
        raise BackupToolError("no se encontró la herramienta psql.") from error
    except subprocess.TimeoutExpired as error:
        raise BackupToolError("cargar el respaldo tardó demasiado.") from error
    if result.returncode != 0:
        lines = result.stderr.decode("utf-8", "replace").strip().splitlines()
        error = next((line for line in lines if "ERROR" in line), lines[-1] if lines else "psql")
        raise BackupToolError(f"el respaldo no se pudo cargar ({error.strip()[:300]}).")


def _migration_problem(name: str) -> str | None:
    """``None`` if the backup's schema is this version of IMSI or an older one."""
    known = set(MigrationLoader(None, ignore_no_migrations=True).disk_migrations)
    with _connect(name) as conn:
        exists = conn.execute("SELECT to_regclass('public.django_migrations')").fetchone()[0]
        if exists is None:
            return "el respaldo no contiene la estructura de IMSI (falta django_migrations)."
        applied = set(conn.execute("SELECT app, name FROM django_migrations").fetchall())
    newer = sorted(f"{app}.{migration}" for app, migration in applied - known)
    if newer:
        return (
            "el respaldo es de una versión más nueva de IMSI (migraciones desconocidas: "
            f"{', '.join(newer[:3])}{'…' if len(newer) > 3 else ''})."
        )
    return None


class TemporaryDatabaseSandbox(SandboxDatabase):
    """FR-01-09: a temporary database on the same server, dropped at the end."""

    def test(self, dump: bytes) -> SandboxReport:
        name = f"{_settings()['NAME']}_sandbox_{secrets.token_hex(4)}"
        try:
            _create(name)
            _load(name, dump)
            problem = _migration_problem(name)
        except BackupToolError as error:
            return SandboxReport(False, str(error))
        except psycopg.Error as error:
            return SandboxReport(False, f"error de la base de datos aislada ({error.sqlstate}).")
        finally:
            try:
                _drop(name)
            except psycopg.Error:
                pass
        return SandboxReport(problem is None, problem or "")


def _migrate(name: str) -> None:
    """Migrates the new database through a temporary connection alias, unique per restore.

    Django caches each alias's connection (with its settings) per thread. Removing only the
    settings left the old connection cached, so the next restore in the same worker connected to
    the first restore's database, which no longer existed (OperationalError)."""
    alias = f"restore_target_{secrets.token_hex(4)}"
    settings = _settings()
    # Without the pool: closing a pooled connection keeps it open, and then the new database
    # could not be renamed.
    options = {key: value for key, value in settings["OPTIONS"].items() if key != "pool"}
    connections.databases[alias] = {
        **settings,
        "NAME": name,
        "ATOMIC_REQUESTS": False,
        "OPTIONS": options,
    }
    try:
        call_command("migrate", database=alias, interactive=False, verbosity=0)
    finally:
        connections[alias].close()
        del connections[alias]  # the cached connection object
        del connections.databases[alias]  # and its settings


def _copy_preserved(target: str) -> None:
    live = _settings()["NAME"]
    with _connect(live) as source, _connect(target) as destination:
        for table, key, mode in PRESERVED_TABLES:
            columns = [
                row[0]
                for row in source.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
                    [table],
                )
            ]
            if not columns:
                continue
            column_list = sql.SQL(", ").join(sql.Identifier(c) for c in columns)
            buffer = bytearray()
            copy_out = sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(
                column_list, sql.Identifier(table)
            )
            with source.cursor().copy(copy_out) as copy:
                for chunk in copy:
                    buffer += chunk
            staging = sql.Identifier(f"keep_{table}")
            destination.execute("SET CONSTRAINTS ALL DEFERRED")
            destination.execute(
                sql.SQL("CREATE TEMP TABLE {} (LIKE {} INCLUDING DEFAULTS) ON COMMIT DROP").format(
                    staging, sql.Identifier(table)
                )
            )
            copy_in = sql.SQL("COPY {} ({}) FROM STDIN").format(staging, column_list)
            with destination.cursor().copy(copy_in) as copy:
                copy.write(bytes(buffer))
            if mode == "replace":
                destination.execute(sql.SQL("DELETE FROM {}").format(sql.Identifier(table)))
                destination.execute(
                    sql.SQL("INSERT INTO {} ({}) SELECT {} FROM {}").format(
                        sql.Identifier(table), column_list, column_list, staging
                    )
                )
            else:  # insert-only audit log: add what the backup does not have
                destination.execute(
                    sql.SQL(
                        "INSERT INTO {t} ({c}) SELECT {c} FROM {s} k WHERE NOT EXISTS "
                        "(SELECT 1 FROM {t} a WHERE a.{k} = k.{k})"
                    ).format(
                        t=sql.Identifier(table), c=column_list, s=staging, k=sql.Identifier(key)
                    )
                )
        destination.commit()


def _swap(live: str, target: str) -> None:
    old = f"{live}_before_restore_{secrets.token_hex(4)}"
    connections.close_all()  # this process's own connections to production
    with _admin_connection() as conn:
        conn.execute(
            sql.SQL("ALTER DATABASE {} WITH ALLOW_CONNECTIONS false").format(sql.Identifier(live))
        )
        try:
            for attempt in range(SWAP_ATTEMPTS):
                conn.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()",
                    [live],
                )
                try:
                    conn.execute(
                        sql.SQL("ALTER DATABASE {} RENAME TO {}").format(
                            sql.Identifier(live), sql.Identifier(old)
                        )
                    )
                    break
                except psycopg.errors.ObjectInUse:
                    if attempt == SWAP_ATTEMPTS - 1:
                        raise
                    time.sleep(0.5)
        except psycopg.Error as error:
            conn.execute(
                sql.SQL("ALTER DATABASE {} WITH ALLOW_CONNECTIONS true").format(
                    sql.Identifier(live)
                )
            )
            raise BackupToolError("no se pudo cerrar las conexiones a la base de datos.") from error
        try:
            conn.execute(
                sql.SQL("ALTER DATABASE {} RENAME TO {}").format(
                    sql.Identifier(target), sql.Identifier(live)
                )
            )
        except psycopg.Error as error:
            conn.execute(
                sql.SQL("ALTER DATABASE {} RENAME TO {}").format(
                    sql.Identifier(old), sql.Identifier(live)
                )
            )
            conn.execute(
                sql.SQL("ALTER DATABASE {} WITH ALLOW_CONNECTIONS true").format(
                    sql.Identifier(live)
                )
            )
            raise BackupToolError("no se pudo activar la base restaurada.") from error
        conn.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(old)))


class SwapDatabaseRestorer(DatabaseRestorer):
    def restore(self, dump: bytes) -> None:
        live = _settings()["NAME"]
        target = f"{live}_restore_{secrets.token_hex(4)}"
        try:
            _create(target)
            _load(target, dump)
            _migrate(target)
            _copy_preserved(target)
        except BackupToolError:
            _drop(target)
            raise
        except Exception as error:
            _drop(target)
            raise BackupToolError(
                f"no se pudo preparar la base restaurada ({type(error).__name__})."
            ) from error
        try:
            _swap(live, target)
        except BackupToolError:
            _drop(target)
            raise


class CacheMaintenanceMode(MaintenanceMode):
    def start(self) -> None:
        maintenance.start()

    def end(self) -> None:
        maintenance.end()

    def is_on(self) -> bool:
        return maintenance.is_on()


class AuthSessionCloser(SessionCloser):
    """Through the authentication module's inbound port."""

    def __init__(self, auth) -> None:
        self._auth = auth

    def close_all_sessions(self) -> None:
        self._auth.terminate_all_sessions("SYSTEM_RESTORED")


class CeleryRestoreJobs(RestoreJobs):
    """Enqueued after the request commits, so the task sees the new process row."""

    def verify_later(self, process_id) -> None:
        from django.db import transaction

        from ..tasks import verify_restore

        transaction.on_commit(lambda: verify_restore.delay(str(process_id)), robust=True)

    def restore_later(self, process_id) -> None:
        from django.db import transaction

        from ..tasks import run_restore

        transaction.on_commit(lambda: run_restore.delay(str(process_id)), robust=True)
