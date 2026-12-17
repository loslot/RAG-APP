"""Conversation, message, and full-text search persistence in SQLite."""

import json
import sqlite3
import uuid

from .connection import connect, now_iso

CONV_COLUMNS = "id, title, created_at, updated_at, pinned, project_id"


def _conv(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["pinned"] = bool(d["pinned"])
    return d


def create_conversation(title: str, project_id: str | None = None) -> dict:
    """Create a conversation optionally inside a project."""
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
    """Return one conversation record or None."""
    with connect() as conn:
        row = conn.execute(f"SELECT {CONV_COLUMNS} FROM conversations WHERE id = ?", (conv_id,)).fetchone()
    return _conv(row) if row else None


def list_conversations(project_id: str | None = None) -> list[dict]:
    """List conversations newest first, optionally filtered by project."""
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
    """Delete a conversation and its cascaded messages."""
    with connect() as conn:
        conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))


def _like(text: str) -> str:
    """LIKE pattern for a plain substring (escape % and _)."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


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


def add_message(
    conv_id: str,
    role: str,
    content: str,
    sources: list | None = None,
    meta: dict | None = None,
) -> None:
    """Append a user or assistant message and bump conversation `updated_at`."""
    now = now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (conversation_id, role, content, sources_json, meta_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                conv_id,
                role,
                content,
                json.dumps(sources, ensure_ascii=False) if sources is not None else None,
                json.dumps(meta, ensure_ascii=False) if meta is not None else None,
                now,
            ),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))


def get_messages(conv_id: str, limit: int | None = None) -> list[dict]:
    """Messages oldest -> newest. With `limit`, only the most recent ones."""
    sql = (
        "SELECT id, conversation_id, role, content, sources_json, meta_json, created_at "
        "FROM messages WHERE conversation_id = ? ORDER BY id DESC"
    )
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
        raw_meta = m.pop("meta_json", None)
        meta = json.loads(raw_meta) if raw_meta else {}
        mode = meta.get("agent_mode", "rag")
        # Normalize legacy mode values if present in existing app.db rows
        if mode in ("document_agent",):
            mode = "agent"
        elif mode == "web_agent":
            mode = "web"
        m["agent_mode"] = mode
        m["agent_steps"] = meta.get("agent_steps", [])
        msgs.append(m)
    return msgs
