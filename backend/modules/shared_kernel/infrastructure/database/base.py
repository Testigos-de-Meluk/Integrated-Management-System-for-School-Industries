"""Django's PostgreSQL backend, with a connection pool that recovers at once (settings ENGINE).

NFR-05-01, Singleton: Django keeps ONE pool per process, shared by its threads.

After a restore, or if PostgreSQL restarts, every connection of the pool is broken. psycopg's own
check finds them one by one and waits longer after each one, so a person alone waited 10 s and then
got an error, again and again. This one checks the whole pool as soon as it finds a broken
connection (found in phase 5, ``load/restore.py``).
"""

from django.db.backends.postgresql import base
from psycopg import OperationalError
from psycopg_pool import ConnectionPool

ATTEMPTS = 3


class DatabaseWrapper(base.DatabaseWrapper):
    def get_new_connection(self, conn_params):
        connection = super().get_new_connection(conn_params)
        if not self.pool:
            return connection
        for _ in range(ATTEMPTS):
            try:
                ConnectionPool.check_connection(connection)
                return connection
            except OperationalError:
                self.pool.putconn(connection)
                self.pool.check()  # replaces all the broken ones
                connection = super().get_new_connection(conn_params)
        return connection
