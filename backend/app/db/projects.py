"""Project folder persistence in SQLite."""

import uuid

from .connection import connect, now_iso

_PROJECT_SELECT = """
    SELECT p.*, (SELECT COUNT(*) FROM conversations c WHERE c.project_id = p.id) AS conversation_count
    FROM projects p
"""


def create_project(name: str, description: str = "") -> dict:
    """Create a project folder."""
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


def get_project(project_id: str) -> dict | None:
    """Return a project with its conversation count, or None."""
    with connect() as conn:
        row = conn.execute(_PROJECT_SELECT + " WHERE p.id = ?", (project_id,)).fetchone()
    return dict(row) if row else None


def list_projects() -> list[dict]:
    """List all projects ordered newest first."""
    with connect() as conn:
        rows = conn.execute(_PROJECT_SELECT + " ORDER BY p.updated_at DESC").fetchall()
    return [dict(r) for r in rows]


def update_project(project_id: str, **fields) -> dict | None:
    """Update a project's name and/or description."""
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
