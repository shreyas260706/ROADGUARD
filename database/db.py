"""SQLite connection and schema initialization helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from utils.helpers import PROJECT_ROOT, load_config

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve the SQLite database path relative to project root if needed."""
    if db_path is None:
        cfg = load_config()
        db_path = cfg.get("database", {}).get("path", "database/roadguard.db")
    path = Path(db_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def init_db(db_path: str | Path | None = None) -> Path:
    """Create database tables and indexes if they do not exist."""
    resolved = resolve_db_path(db_path)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(resolved)
    try:
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()
    return resolved


@contextmanager
def get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with Row factory and FK enforcement."""
    resolved = init_db(db_path)
    conn = sqlite3.connect(resolved)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
