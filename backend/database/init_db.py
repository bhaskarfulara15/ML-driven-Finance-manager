"""Initialize the MySQL database and tables from database/schema.sql."""

from pathlib import Path
import sys

import mysql.connector
from mysql.connector import Error as MySQLError

# Ensure project root is importable when running as a standalone script
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Config, get_config
from backend.database.db import get_db_config


def split_sql_statements(sql_text: str) -> list[str]:
    """Split a SQL script into individual non-empty statements, stripping line comments."""
    cleaned_lines: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        cleaned_lines.append(line)

    joined = "\n".join(cleaned_lines)
    return [stmt.strip() for stmt in joined.split(";") if stmt.strip()]


def initialize_database(
    schema_path: Path | None = None,
    config: type[Config] | None = None,
) -> list[str]:
    """Execute schema.sql against MySQL and return the list of created tables."""
    cfg = config or get_config()
    target_schema = schema_path or cfg.SCHEMA_PATH
    if not target_schema.exists():
        raise FileNotFoundError(f"Schema file not found: {target_schema}")

    sql_text = target_schema.read_text(encoding="utf-8")
    statements = split_sql_statements(sql_text)

    conn = None
    try:
        conn = mysql.connector.connect(**get_db_config(cfg, include_database=False))
        cursor = conn.cursor()
        try:
            for statement in statements:
                cursor.execute(statement)
            conn.commit()

            cursor.execute(f"USE `{cfg.DB_NAME}`")
            cursor.execute("SHOW TABLES")
            tables = [row[0] for row in cursor.fetchall()]
            return tables
        finally:
            cursor.close()
    except MySQLError as exc:
        if conn is not None and conn.is_connected():
            conn.rollback()
        raise RuntimeError(f"Failed to initialize MySQL database: {exc}") from exc
    finally:
        if conn is not None and conn.is_connected():
            conn.close()


if __name__ == "__main__":
    try:
        created_tables = initialize_database()
        print("MySQL database initialized successfully.")
        print(f"Tables ({len(created_tables)}): {', '.join(created_tables)}")
    except Exception as error:
        print(f"Database initialization error: {error}", file=sys.stderr)
        sys.exit(1)
