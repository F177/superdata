import psycopg2
from psycopg2 import pool
from psycopg2.extensions import connection
from config.settings import settings

_pool: pool.SimpleConnectionPool | None = None


def _get_pool() -> pool.SimpleConnectionPool:
    global _pool
    if _pool is None:
        _pool = pool.SimpleConnectionPool(1, 10, settings.postgres_url)
    return _pool


def get_conn() -> connection:
    return _get_pool().getconn()


def put_conn(conn: connection) -> None:
    _get_pool().putconn(conn)
