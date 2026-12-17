"""MySQL database connection pool and parameterized query helpers."""

from contextlib import contextmanager
from typing import Any, Iterator, Sequence

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import pooling

from backend.config import Config, get_config

_POOL: pooling.MySQLConnectionPool | None = None


class DatabaseError(Exception):
    """Raised when a MySQL database connection or query fails."""


def get_db_config(config: type[Config] | None = None, include_database: bool = True) -> dict[str, Any]:
    """Build a mysql-connector configuration dictionary from Config."""
    cfg = config or get_config()
    params: dict[str, Any] = {
        "host": cfg.DB_HOST,
        "port": cfg.DB_PORT,
        "user": cfg.DB_USER,
        "password": cfg.DB_PASSWORD,
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
        "autocommit": False,
    }
    if include_database:
        params["database"] = cfg.DB_NAME
    return params


def init_connection_pool(config: type[Config] | None = None) -> pooling.MySQLConnectionPool:
    """Initialize (or return) the shared MySQL connection pool."""
    global _POOL
    if _POOL is not None:
        return _POOL

    cfg = config or get_config()
    try:
        _POOL = pooling.MySQLConnectionPool(
            pool_name=cfg.DB_POOL_NAME,
            pool_size=cfg.DB_POOL_SIZE,
            pool_reset_session=True,
            **get_db_config(cfg, include_database=True),
        )
        return _POOL
    except MySQLError as exc:
        raise DatabaseError(f"Failed to initialize MySQL connection pool: {exc}") from exc


def reset_connection_pool() -> None:
    """Clear the cached pool reference (useful when switching configs in tests)."""
    global _POOL
    _POOL = None


@contextmanager
def get_connection(config: type[Config] | None = None) -> Iterator[mysql.connector.MySQLConnection]:
    """Yield a pooled MySQL connection with automatic commit/rollback and cleanup."""
    pool = init_connection_pool(config)
    conn = None
    try:
        conn = pool.get_connection()
        yield conn
        conn.commit()
    except MySQLError as exc:
        if conn is not None and conn.is_connected():
            conn.rollback()
        raise DatabaseError(f"MySQL error: {exc}") from exc
    except Exception:
        if conn is not None and conn.is_connected():
            conn.rollback()
        raise
    finally:
        if conn is not None and conn.is_connected():
            conn.close()


def fetch_one(
    query: str,
    params: Sequence[Any] | dict[str, Any] | None = None,
    config: type[Config] | None = None,
) -> dict[str, Any] | None:
    """Execute a parameterized SELECT query and return a single row as a dict."""
    with get_connection(config) as conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(query, params or ())
            return cursor.fetchone()
        finally:
            cursor.close()


def fetch_all(
    query: str,
    params: Sequence[Any] | dict[str, Any] | None = None,
    config: type[Config] | None = None,
) -> list[dict[str, Any]]:
    """Execute a parameterized SELECT query and return all rows as dicts."""
    with get_connection(config) as conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(query, params or ())
            return list(cursor.fetchall())
        finally:
            cursor.close()


def execute_query(
    query: str,
    params: Sequence[Any] | dict[str, Any] | None = None,
    config: type[Config] | None = None,
) -> dict[str, int]:
    """Execute a parameterized INSERT/UPDATE/DELETE query and return row metadata."""
    with get_connection(config) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(query, params or ())
            return {
                "rowcount": cursor.rowcount,
                "lastrowid": cursor.lastrowid,
            }
        finally:
            cursor.close()


def execute_many(
    query: str,
    params_list: Sequence[Sequence[Any] | dict[str, Any]],
    config: type[Config] | None = None,
) -> int:
    """Execute a parameterized batch query and return affected row count."""
    if not params_list:
        return 0
    with get_connection(config) as conn:
        cursor = conn.cursor()
        try:
            cursor.executemany(query, params_list)
            return cursor.rowcount
        finally:
            cursor.close()


def check_connection(config: type[Config] | None = None) -> tuple[bool, str]:
    """Verify MySQL connectivity and return (ok, status_message)."""
    try:
        row = fetch_one("SELECT DATABASE() AS db_name, VERSION() AS mysql_version", config=config)
        if row:
            return True, f"Connected to MySQL {row['mysql_version']} (database: {row['db_name']})"
        return False, "Connected to MySQL, but health query returned no rows."
    except DatabaseError as exc:
        return False, str(exc)
