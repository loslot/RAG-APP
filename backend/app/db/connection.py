"""SQLite connection, schema definition, and forward-only migrations."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from ..config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id          TEXT PRIMARY KEY,
    file_name   TEXT NOT NULL,
    file_type   TEXT NOT NULL,
    size_bytes  INTEGER NOT NULL,
    sha256      TEXT NOT NULL,
    status      TEXT NOT NULL,          -- processing | ready | error
    error       TEXT,
    num_pages   INTEGER DEFAULT 0,
    num_chunks  INTEGER DEFAULT 0,
    upload_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    pinned     INTEGER NOT NULL DEFAULT 0,
    project_id TEXT REFERENCES projects(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL,      -- user | assistant
    content         TEXT NOT NULL,
    sources_json    TEXT,               -- JSON list of sources (assistant only)
    meta_json       TEXT,               -- JSON object (agent_mode, agent_steps)
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
"""

# Columns added after the first release: (table, column, definition).
# init_db() adds any that an older app.db is missing, keeping all data.
MIGRATIONS = [
    ("conversations", "pinned", "INTEGER NOT NULL DEFAULT 0"),
    ("conversations", "project_id", "TEXT REFERENCES projects(id) ON DELETE SET NULL"),
    ("messages", "meta_json", "TEXT"),
]


def now_iso() -> str:
    """UTC timestamp formatted to seconds precision."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, roll back on error, always close."""
    path = get_settings().sqlite_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row  # rows behave like dicts
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Ensure tables/indexes exist, apply missing columns, and mark stale jobs."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        for table, column, definition in MIGRATIONS:
            existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_project ON conversations(project_id)")
        # Documents stuck in "processing" when the server stopped can't finish.
        conn.execute(
            "UPDATE documents SET status='error', error='Server restarted during processing' "
            "WHERE status='processing'"
        )
