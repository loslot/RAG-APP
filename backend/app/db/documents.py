"""Document metadata persistence in SQLite."""

import uuid

from .connection import connect, now_iso


def create_document(file_name: str, file_type: str, size_bytes: int, sha256: str) -> dict:
    """Insert a new document row in the `processing` state."""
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
    """Update ingestion status/counts for a document."""
    allowed = {"status", "error", "num_pages", "num_chunks"}
    if not fields or not set(fields) <= allowed:
        raise ValueError(f"Can only update {allowed}")
    sets = ", ".join(f"{k} = :{k}" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE documents SET {sets} WHERE id = :id", {**fields, "id": doc_id})


def get_document(doc_id: str) -> dict | None:
    """Return one document record or None."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return dict(row) if row else None


def find_document_by_hash(sha256: str) -> dict | None:
    """Return a non-errored document matching `sha256`, for duplicate detection."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE sha256 = ? AND status != 'error'", (sha256,)
        ).fetchone()
    return dict(row) if row else None


def list_documents() -> list[dict]:
    """List all documents ordered newest first."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY upload_date DESC").fetchall()
    return [dict(r) for r in rows]


def delete_document(doc_id: str) -> None:
    """Delete a document row by ID."""
    with connect() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
