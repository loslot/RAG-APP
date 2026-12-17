"""Chat and streaming Agentic RAG routes."""

import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from .. import agent
from ..schemas import AskRequest, AskResponse
from .errors import http_error

router = APIRouter(tags=["chat"])


@router.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    """Answer a question via the Agentic RAG workflow synchronously."""
    try:
        result = agent.ask(
            req.question,
            req.conversation_id,
            req.top_k,
            req.project_id,
            req.doc_ids,
            req.answer_lang,
            req.agent_mode,
            req.web_search,
        )
    except Exception as exc:
        raise http_error(exc) from exc
    return AskResponse(**result.__dict__)


@router.post("/ask/stream")
def ask_stream(req: AskRequest) -> StreamingResponse:
    """
    Streams the answer as NDJSON: one JSON object per line.
    Event types: meta, step, token, done, error (see agent.ask_stream).
    """
    try:
        agent.validate_ask(req.question, req.conversation_id, req.project_id, req.doc_ids)
    except Exception as exc:
        raise http_error(exc) from exc

    def events():
        try:
            for event in agent.ask_stream(
                req.question,
                req.conversation_id,
                req.top_k,
                req.project_id,
                req.doc_ids,
                req.answer_lang,
                req.agent_mode,
                req.web_search,
            ):
                # ensure_ascii=False keeps Khmer readable instead of \u17xx escapes
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except Exception as exc:
            message = http_error(exc).detail
            yield json.dumps({"type": "error", "message": message}, ensure_ascii=False) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson; charset=utf-8")
