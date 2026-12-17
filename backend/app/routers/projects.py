"""Project folder CRUD routes."""

from fastapi import APIRouter, HTTPException

from .. import db
from ..schemas import ProjectCreate, ProjectOut, ProjectUpdate
from .errors import http_error

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects() -> list[dict]:
    return db.list_projects()


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectCreate) -> dict:
    try:
        return db.create_project(body.name, body.description)
    except ValueError as exc:
        raise http_error(exc) from exc


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str) -> dict:
    project = db.get_project(project_id)
    if project is None:
        raise HTTPException(404, "Project not found.")
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: str, body: ProjectUpdate) -> dict:
    if db.get_project(project_id) is None:
        raise HTTPException(404, "Project not found.")
    fields = body.model_dump(exclude_none=True)
    if not fields:
        return db.get_project(project_id)
    try:
        return db.update_project(project_id, **fields)
    except ValueError as exc:
        raise http_error(exc) from exc


@router.delete("/{project_id}")
def delete_project(project_id: str) -> dict:
    """Deletes the project only; its conversations are kept."""
    if db.get_project(project_id) is None:
        raise HTTPException(404, "Project not found.")
    db.delete_project(project_id)
    return {"deleted": project_id}
