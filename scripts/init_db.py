
"""
Initialize the MySQL database strictly from database/schema.sql.

Usage:
    python scripts/init_db.py
"""

import os
import pathlib
import re
import sys

import pymysql

# Locate project root
BASE_DIR = pathlib.Path(__file__).resolve().parents[1]
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"

# Make project modules available
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv

# Load environment variables from this project's .env
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

from app.services.settings_service import DEFAULT_SETTINGS
from app.validators import is_valid_db_name


def _split_sql_statements(sql_text: str) -> list[str]:
    """Strip single-line SQL comments and split SQL statements."""
    lines = []

    for line in sql_text.splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("--"):
            continue

        lines.append(line)

    cleaned = "\n".join(lines)

    return [
        statement.strip()
        for statement in cleaned.split(";")
        if statement.strip()
    ]


def init_tables_and_defaults():

    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "330"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "").strip()
    db_name = os.getenv("DB_NAME", "").strip()

    # Safety: never initialize the original database
    if db_name != "calibo_attendance_new":
        raise ValueError(
            "SAFETY STOP: DB_NAME must be "
            "'calibo_attendance_new'. Original database will not be modified."
        )

    if not is_valid_db_name(db_name):
        raise ValueError(f"Invalid database name: {db_name!r}")

    if not password:
        raise ValueError(
            "DB_PASSWORD is missing from the project's .env file."
        )

    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(
            f"Schema file not found: {SCHEMA_PATH}"
        )

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    # Force CREATE DATABASE and USE statements to target the new database
    schema_sql = re.sub(
        r"(?im)^(\s*CREATE\s+DATABASE\s+IF\s+NOT\s+EXISTS\s+).+?(\s*)$",
        lambda match: f"{match.group(1)}`{db_name}`{match.group(2)}",
        schema_sql,
    )

    schema_sql = re.sub(
        r"(?im)^(\s*USE\s+).+?(\s*;?\s*)$",
        lambda match: f"{match.group(1)}`{db_name}`{match.group(2)}",
        schema_sql,
    )

    statements = _split_sql_statements(schema_sql)

    print(f"Target database: {db_name}")
    print(f"Schema file: {SCHEMA_PATH}")

    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        charset="utf8mb4",
        autocommit=False,
    )

    try:
        with conn.cursor() as cur:

            for stmt in statements:
                print("\nExecuting SQL:\n", stmt[:500])
                cur.execute(stmt)

            # Select only the new database
            cur.execute(f"USE `{db_name}`")

            # Insert default settings safely
            for key, (value, description) in DEFAULT_SETTINGS.items():
                cur.execute(
                    """
                    INSERT INTO system_settings
                    (setting_key, setting_value, description)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    description = VALUES(description)
                    """,
                    (key, value, description),
                )

        conn.commit()

        print(
            f"\nDatabase '{db_name}' initialized successfully "
            f"from database/schema.sql."
        )
        print(f"Executed {len(statements)} SQL statements.")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    init_tables_and_defaults()
