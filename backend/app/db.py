"""
Small SQLite database for app data that is NOT vectors:
- documents:      what was uploaded + processing status
- projects:       folders that group conversations
- conversations:  chat sessions (Phase 8), can be pinned / put in a project
- messages:       questions/answers inside a conversation

SQLite is a whole SQL database in one file (data/app.db) — no server needed.
Python ships with it (`sqlite3` module). SQLite stores text as UTF-8.
"""

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import get_settings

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
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
"""

# Columns added after the first release: (table, column, definition).
# init_db() adds any that an older app.db is missing, keeping all data.
MIGRATIONS = [
    ("conversations", "pinned", "INTEGER NOT NULL DEFAULT 0"),
    ("conversations", "project_id", "TEXT REFERENCES projects(id) ON DELETE SET NULL"),
]


def now_iso() -> str:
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


# ---------------- documents ----------------

def create_document(file_name: str, file_type: str, size_bytes: int, sha256: str) -> dict:
    doc = {
        "id": uuid.uuid4().hex,
        "file_name": file_name,
        "file_type": file_type,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "status": "processing",
        "error": None,
        "num_pages": 0,
        "num_chunks": 0,
        "upload_date": now_iso(),
    }
    with connect() as conn:
        conn.execute(
            "INSERT INTO documents VALUES (:id,:file_name,:file_type,:size_bytes,:sha256,"
            ":status,:error,:num_pages,:num_chunks,:upload_date)",
            doc,
        )
    return doc


def update_document(doc_id: str, **fields) -> None:
    allowed = {"status", "error", "num_pages", "num_chunks"}
    if not fields or not set(fields) <= allowed:
        raise ValueError(f"Can only update {allowed}")
    sets = ", ".join(f"{k} = :{k}" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE documents SET {sets} WHERE id = :id", {**fields, "id": doc_id})


def get_document(doc_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return dict(row) if row else None


def find_document_by_hash(sha256: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE sha256 = ? AND status != 'error'", (sha256,)
        ).fetchone()
    return dict(row) if row else None


def list_documents() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY upload_date DESC").fetchall()
    return [dict(r) for r in rows]


def delete_document(doc_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))


# ---------------- conversations ----------------

CONV_COLUMNS = "id, title, created_at, updated_at, pinned, project_id"


def _conv(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["pinned"] = bool(d["pinned"])
    return d


def create_conversation(title: str, project_id: str | None = None) -> dict:
    now = now_iso()
    conv = {
        "id": uuid.uuid4().hex,
        "title": title[:80],
        "created_at": now,
        "updated_at": now,
        "pinned": False,
        "project_id": project_id,
    }
    with connect() as conn:
        conn.execute(
            f"INSERT INTO conversations ({CONV_COLUMNS}) "
            "VALUES (:id,:title,:created_at,:updated_at,:pinned,:project_id)",
            conv,
        )
    return conv


def get_conversation(conv_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(f"SELECT {CONV_COLUMNS} FROM conversations WHERE id = ?", (conv_id,)).fetchone()
    return _conv(row) if row else None


def list_conversations(project_id: str | None = None) -> list[dict]:
    sql = f"SELECT {CONV_COLUMNS} FROM conversations"
    params: tuple = ()
    if project_id:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    with connect() as conn:
        rows = conn.execute(sql + " ORDER BY updated_at DESC", params).fetchall()
    return [_conv(r) for r in rows]


def update_conversation(conv_id: str, **fields) -> dict | None:
    """Change title / pinned / project_id. Does not bump updated_at (keeps list order)."""
    allowed = {"title", "pinned", "project_id"}
    if not fields or not set(fields) <= allowed:
        raise ValueError(f"Can only update {allowed}")
    if "title" in fields:
        fields["title"] = fields["title"].strip()[:120]
        if not fields["title"]:
            raise ValueError("Title cannot be empty.")
    if "pinned" in fields:
        fields["pinned"] = int(bool(fields["pinned"]))
    sets = ", ".join(f"{k} = :{k}" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE conversations SET {sets} WHERE id = :id", {**fields, "id": conv_id})
    return get_conversation(conv_id)


def delete_conversation(conv_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))


def _like(text: str) -> str:
    """LIKE pattern for a plain substring (escape % and _)."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_conversations(query: str, limit: int = 30) -> list[dict]:
    """
    Conversations whose title or any message contains `query`
    (case-insensitive for Latin letters; Khmer matches exactly).
    Each result gets a `snippet` from the first matching message.
    """
    pattern = _like(query.strip())
    with connect() as conn:
        rows = conn.execute(
            f"""
            SELECT {", ".join("c." + c.strip() for c in CONV_COLUMNS.split(","))},
                   (SELECT m.content FROM messages m
                    WHERE m.conversation_id = c.id AND m.content LIKE :p ESCAPE '\\'
                    ORDER BY m.id LIMIT 1) AS match_text
            FROM conversations c
            WHERE c.title LIKE :p ESCAPE '\\'
               OR EXISTS (SELECT 1 FROM messages m
                          WHERE m.conversation_id = c.id AND m.content LIKE :p ESCAPE '\\')
            ORDER BY c.updated_at DESC
            LIMIT :limit
            """,
            {"p": pattern, "limit": limit},
        ).fetchall()
    results = []
    for r in rows:
        d = _conv(r)
        d["snippet"] = _snippet(d.pop("match_text") or "", query)
        results.append(d)
    return results


def _snippet(text: str, query: str, width: int = 140) -> str:
    """~width characters of `text` around the first match of `query`."""
    if not text:
        return ""
    i = text.lower().find(query.strip().lower())
    if i < 0:
        return text[:width]
    start = max(0, i - width // 3)
    out = text[start : start + width].replace("\n", " ")
    return ("…" if start > 0 else "") + out + ("…" if start + width < len(text) else "")


# ---------------- projects ----------------

def create_project(name: str, description: str = "") -> dict:
    name = name.strip()[:80]
    if not name:
        raise ValueError("Project name cannot be empty.")
    now = now_iso()
    project = {
        "id": uuid.uuid4().hex,
        "name": name,
        "description": description.strip()[:1000],
        "created_at": now,
        "updated_at": now,
    }
    with connect() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES (:id,:name,:description,:created_at,:updated_at)",
            project,
        )
    return {**project, "conversation_count": 0}


_PROJECT_SELECT = """
    SELECT p.*, (SELECT COUNT(*) FROM conversations c WHERE c.project_id = p.id) AS conversation_count
    FROM projects p
"""


def get_project(project_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(_PROJECT_SELECT + " WHERE p.id = ?", (project_id,)).fetchone()
    return dict(row) if row else None


def list_projects() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(_PROJECT_SELECT + " ORDER BY p.updated_at DESC").fetchall()
    return [dict(r) for r in rows]


def update_project(project_id: str, **fields) -> dict | None:
    allowed = {"name", "description"}
    if not fields or not set(fields) <= allowed:
        raise ValueError(f"Can only update {allowed}")
    if "name" in fields:
        fields["name"] = fields["name"].strip()[:80]
        if not fields["name"]:
            raise ValueError("Project name cannot be empty.")
    if "description" in fields:
        fields["description"] = fields["description"].strip()[:1000]
    fields["updated_at"] = now_iso()
    sets = ", ".join(f"{k} = :{k}" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE projects SET {sets} WHERE id = :id", {**fields, "id": project_id})
    return get_project(project_id)


def delete_project(project_id: str) -> None:
    """Delete the project; its conversations are kept (moved out of the project)."""
    with connect() as conn:
        conn.execute("UPDATE conversations SET project_id = NULL WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))


def add_message(conv_id: str, role: str, content: str, sources: list | None = None) -> None:
    now = now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (conversation_id, role, content, sources_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (conv_id, role, content, json.dumps(sources, ensure_ascii=False) if sources is not None else None, now),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))


def get_messages(conv_id: str, limit: int | None = None) -> list[dict]:
    """Messages oldest -> newest. With `limit`, only the most recent ones."""
    sql = "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id DESC"
    params: tuple = (conv_id,)
    if limit is not None:
        sql += " LIMIT ?"
        params += (limit,)
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    msgs = []
    for r in reversed(rows):
        m = dict(r)
        raw = m.pop("sources_json")
        m["sources"] = json.loads(raw) if raw else []
        msgs.append(m)
    return msgs
