"""Conversation history and full-text search routes."""

from fastapi import APIRouter, HTTPException, Query

from .. import db
from ..schemas import ConversationDetail, ConversationOut, ConversationUpdate, SearchResult
from .errors import http_error

router = APIRouter(tags=["chat"])


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(project_id: str | None = Query(None, description="Only this project")) -> list[dict]:
    return db.list_conversations(project_id)


@router.get("/search", response_model=list[SearchResult])
def search(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(30, ge=1, le=100),
) -> list[dict]:
    """Find conversations by title or message text."""
    return db.search_conversations(q, limit)


@router.get("/conversations/{conv_id}", response_model=ConversationDetail)
def get_conversation(conv_id: str) -> dict:
    conv = db.get_conversation(conv_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found.")
    return {**conv, "messages": db.get_messages(conv_id)}


@router.patch("/conversations/{conv_id}", response_model=ConversationOut)
def update_conversation(conv_id: str, update: ConversationUpdate) -> dict:
    """Rename, pin/unpin, or move to a project (project_id: null = remove)."""
    if db.get_conversation(conv_id) is None:
        raise HTTPException(404, "Conversation not found.")
    # model_fields_set tells "project_id": null (remove) apart from not sent.
    fields = {k: getattr(update, k) for k in update.model_fields_set}
    if fields.get("title", "") is None or fields.get("pinned", False) is None:
        raise HTTPException(400, "title and pinned cannot be null.")
    if fields.get("project_id") and db.get_project(fields["project_id"]) is None:
        raise HTTPException(404, "Project not found.")
    if not fields:
        return db.get_conversation(conv_id)
    try:
        return db.update_conversation(conv_id, **fields)
    except ValueError as exc:
        raise http_error(exc) from exc


@router.delete("/conversations/{conv_id}")
def delete_conversation(conv_id: str) -> dict:
    if db.get_conversation(conv_id) is None:
        raise HTTPException(404, "Conversation not found.")
    db.delete_conversation(conv_id)
    return {"deleted": conv_id}
