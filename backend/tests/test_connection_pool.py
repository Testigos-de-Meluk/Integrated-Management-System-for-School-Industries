"""The connection pool must survive PostgreSQL closing its connections (a restore, a restart)."""

import time

import pytest
from django.db import connection

from modules.shared_kernel.infrastructure.database.base import DatabaseWrapper

SIZE = 6

pytestmark = pytest.mark.django_db


@pytest.fixture
def new_connection():
    """Creates connections that share one pool, like the threads of the server."""
    settings = {
        **connection.settings_dict,
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": False,
        "OPTIONS": {"pool": {"min_size": 1, "max_size": SIZE, "timeout": 5}},
    }
    created = []

    def create() -> DatabaseWrapper:
        created.append(DatabaseWrapper(settings, alias="default"))
        return created[-1]

    yield create
    for wrapper in created:
        wrapper.close()
    created[0].close_pool()


def backend_pid(wrapper: DatabaseWrapper) -> int:
    with wrapper.cursor() as cursor:
        cursor.execute("SELECT pg_backend_pid()")
        return cursor.fetchone()[0]


def test_the_connections_are_reused(new_connection):
    pids = set()
    for _ in range(10):
        person = new_connection()
        pids.add(backend_pid(person))
        person.close()  # back to the pool

    assert len(pids) <= 2  # the pool can open a second one while it starts


def test_it_recovers_at_once_when_every_connection_is_closed(new_connection):
    people = [new_connection() for _ in range(SIZE)]
    pids = [backend_pid(person) for person in people]
    assert len(set(pids)) == SIZE
    for person in people:
        person.close()
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(pg_terminate_backend(pid)) FROM unnest(%s) AS pid", [pids])
        assert cursor.fetchone()[0] == SIZE
    time.sleep(0.2)  # PostgreSQL closes them after answering

    started = time.monotonic()
    pid = backend_pid(new_connection())

    assert pid not in pids
    assert time.monotonic() - started < 2
