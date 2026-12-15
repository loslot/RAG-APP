"""
FastAPI app: all HTTP routes.

Run (from backend/):   uvicorn app.main:app --reload
Interactive docs:      http://localhost:8000/docs
"""

import json
import logging
import os
import signal
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from . import db, embeddings, ingest, ollama_client, rag, vectorstore
from pydantic import ValidationError

from .config import Settings, get_settings, reset_overrides, save_overrides
from .llm import LLMError, get_llm
from .loaders import SUPPORTED_EXTENSIONS
from .ollama_client import OllamaUnavailable, get_ollama
from .schemas import (
    AskRequest,
    AskResponse,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    DocumentOut,
    ModelSettings,
    ModelSettingsOut,
    ModelSettingsUpdate,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    SearchResult,
    UploadResult,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("rag")

# Closing the terminal (e.g. quitting VS Code) sends SIGHUP, which uvicorn ignores
# and dies without running shutdown. Turn it into SIGTERM = a clean shutdown,
# so the Ollama models are unloaded (see lifespan).
if hasattr(signal, "SIGHUP"):
    signal.signal(signal.SIGHUP, lambda *_: os.kill(os.getpid(), signal.SIGTERM))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts (before `yield`) and stops (after)."""
    s = get_settings()
    s.uploads_dir.mkdir(parents=True, exist_ok=True)
    db.init_db()
    log.info("LLM provider: %s | embeddings: %s | data: %s", s.llm_provider, s.embed_model, s.data_dir)
    if s.ollama_manage:
        ollama_client.start_server()
    if s.warmup:
        # In the background, so the server starts answering requests right away.
        threading.Thread(target=_warmup, daemon=True).start()
    yield
    if s.ollama_manage:
        ollama_client.stop_server()


def _warmup() -> None:
    """Load both models into memory so the first question doesn't wait ~13 s."""
    for name, load in (("embeddings", embeddings.warmup), ("LLM", lambda: get_llm().warmup())):
        try:
            load()
            log.info("Warm-up: %s model loaded", name)
        except Exception as exc:  # Ollama not running yet: the first question will load it
            log.warning("Warm-up of %s model skipped: %s", name, exc)


app = FastAPI(title="Personal RAG (Khmer + English)", version="1.0.0", lifespan=lifespan)

# CORS lets the Next.js site (another "origin": localhost:3000) call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _http_error(exc: Exception) -> HTTPException:
    """Map our exceptions to HTTP status codes with clear messages."""
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(400, str(exc))
    if isinstance(exc, (LLMError, OllamaUnavailable)):
        return HTTPException(503, str(exc))  # 503 = a service we depend on is down
    log.exception("Unexpected error")
    return HTTPException(500, f"Unexpected error: {exc}")


# ---------------- status ----------------

@app.get("/health", tags=["status"])
def health() -> dict:
    """Check that Ollama is reachable and which models are installed."""
    s = get_settings()
    info: dict = {
        "llm_provider": s.llm_provider,
        "llm_model": s.claude_model if s.llm_provider == "claude" else s.ollama_model,
        "embed_model": s.embed_model,
        "total_chunks": vectorstore.count_chunks(),
    }
    try:
        installed = [m.model for m in get_ollama().list().models]
        info["ollama"] = "ok"
        info["missing_models"] = [
            m for m in {s.embed_model, *([s.ollama_model] if s.llm_provider == "ollama" else [])}
            if not any(i == m or i.startswith(m + ":") for i in installed)
        ]
    except Exception as exc:
        info["ollama"] = f"unreachable: {exc}"
    return info


@app.get("/config", tags=["status"])
def config() -> dict:
    s = get_settings()
    return {
        "supported_extensions": SUPPORTED_EXTENSIONS,
        "max_upload_mb": s.max_upload_mb,
        "llm_provider": s.llm_provider,
    }


# ---------------- model settings (Settings dialog in the UI) ----------------

CLAUDE_MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
EMBEDDING_FAMILIES = {"bert", "nomic-bert", "xlm-roberta"}


def _model_values(s: Settings) -> ModelSettings:
    return ModelSettings(**{f: getattr(s, f) for f in ModelSettings.model_fields})


def _model_settings_out() -> ModelSettingsOut:
    s = get_settings()
    ollama_models: list[str] = []
    ollama_error = None
    try:
        for m in get_ollama().list().models:
            family = (m.details.family if m.details else "") or ""
            if family.lower() in EMBEDDING_FAMILIES or m.model.split(":")[0] == s.embed_model.split(":")[0]:
                continue  # embedding models can't chat
            ollama_models.append(m.model)
    except Exception as exc:
        ollama_error = f"Cannot list Ollama models: {exc}"
    if s.ollama_model not in ollama_models:
        ollama_models.insert(0, s.ollama_model)
    claude_models = CLAUDE_MODELS if s.claude_model in CLAUDE_MODELS else [s.claude_model, *CLAUDE_MODELS]
    key = s.anthropic_api_key
    return ModelSettingsOut(
        values=_model_values(s),
        defaults=_model_values(Settings()),  # without UI overrides
        ollama_models=ollama_models,
        claude_models=claude_models,
        has_claude_key=bool(key and key.get_secret_value()),
        ollama_error=ollama_error,
    )


def _after_model_change() -> None:
    """Use the new settings from the next question on, and pre-load the model."""
    get_llm.cache_clear()
    if get_settings().warmup:
        threading.Thread(target=_warmup, daemon=True).start()


@app.get("/settings/model", response_model=ModelSettingsOut, tags=["settings"])
def get_model_settings() -> ModelSettingsOut:
    return _model_settings_out()


@app.put("/settings/model", response_model=ModelSettingsOut, tags=["settings"])
def update_model_settings(update: ModelSettingsUpdate) -> ModelSettingsOut:
    changes = update.model_dump(exclude_none=True)
    try:
        save_overrides(changes)
    except ValidationError as exc:
        raise HTTPException(400, "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    _after_model_change()
    return _model_settings_out()


@app.delete("/settings/model", response_model=ModelSettingsOut, tags=["settings"])
def reset_model_settings() -> ModelSettingsOut:
    reset_overrides()
    _after_model_change()
    return _model_settings_out()


# ---------------- documents ----------------

@app.post("/upload", response_model=list[UploadResult], tags=["documents"])
def upload(
    background: BackgroundTasks,
    files: list[UploadFile] = File(..., description="One or more files"),
    wait: bool = Query(False, description="Process before responding (handy for testing)"),
) -> list[UploadResult]:
    s = get_settings()
    results: list[UploadResult] = []
    for f in files:
        name = Path(f.filename or "file").name  # strip any folder path from the name
        ext = Path(name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            results.append(UploadResult(file_name=name, error=f"Unsupported file type '{ext}'."))
            continue
        try:
            tmp, size, sha = ingest.save_stream(f.file, s.max_upload_mb * 1024 * 1024)
        except ingest.UploadTooLarge as exc:
            results.append(UploadResult(file_name=name, error=str(exc)))
            continue
        if size == 0:
            tmp.unlink(missing_ok=True)
            results.append(UploadResult(file_name=name, error="File is empty."))
            continue

        existing = db.find_document_by_hash(sha)
        if existing:
            tmp.unlink(missing_ok=True)
            results.append(UploadResult(file_name=name, document=DocumentOut(**existing), duplicate=True))
            continue

        record = db.create_document(name, ext.lstrip("."), size, sha)
        path = ingest.store_file(tmp, record["id"], name)
        if wait:
            ingest.process_document(record["id"], path, name)
            record = db.get_document(record["id"])
        else:
            background.add_task(ingest.process_document, record["id"], path, name)
        results.append(UploadResult(file_name=name, document=DocumentOut(**record)))
    return results


@app.get("/documents", response_model=list[DocumentOut], tags=["documents"])
def list_documents() -> list[dict]:
    return db.list_documents()


@app.get("/documents/{doc_id}", response_model=DocumentOut, tags=["documents"])
def get_document(doc_id: str) -> dict:
    record = db.get_document(doc_id)
    if record is None:
        raise HTTPException(404, "Document not found.")
    return record


@app.get("/documents/{doc_id}/file", tags=["documents"])
def download_document(doc_id: str) -> FileResponse:
    """The original file, so the UI can open a source (e.g. PDF at page 3)."""
    record = db.get_document(doc_id)
    if record is None:
        raise HTTPException(404, "Document not found.")
    path = ingest.stored_path(doc_id, record["file_name"])
    if not path.is_file():
        raise HTTPException(404, "File is missing on disk.")
    return FileResponse(path, filename=record["file_name"], content_disposition_type="inline")


@app.delete("/documents/{doc_id}", tags=["documents"])
def delete_document(doc_id: str) -> dict:
    if not ingest.delete_document(doc_id):
        raise HTTPException(404, "Document not found.")
    return {"deleted": doc_id}


# ---------------- chat ----------------

@app.post("/ask", response_model=AskResponse, tags=["chat"])
def ask(req: AskRequest) -> AskResponse:
    try:
        result = rag.ask(req.question, req.conversation_id, req.top_k, req.project_id, req.doc_ids, req.answer_lang)
    except Exception as exc:
        raise _http_error(exc) from exc
    return AskResponse(**result.__dict__)


@app.post("/ask/stream", tags=["chat"])
def ask_stream(req: AskRequest) -> StreamingResponse:
    """
    Streams the answer as NDJSON: one JSON object per line.
    Event types: meta, token, done, error (see rag.ask_stream).
    """
    if not req.question.strip():
        raise HTTPException(400, "Question is empty.")
    if req.conversation_id and db.get_conversation(req.conversation_id) is None:
        raise HTTPException(404, "Conversation not found.")
    if req.project_id and not req.conversation_id and db.get_project(req.project_id) is None:
        raise HTTPException(404, "Project not found.")
    if req.doc_ids is not None and not req.doc_ids:
        raise HTTPException(400, "Select at least one source, or search all sources.")

    def events():
        try:
            for event in rag.ask_stream(
                req.question, req.conversation_id, req.top_k, req.project_id, req.doc_ids, req.answer_lang
            ):
                # ensure_ascii=False keeps Khmer readable instead of \u17xx escapes
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except Exception as exc:
            message = _http_error(exc).detail
            yield json.dumps({"type": "error", "message": message}, ensure_ascii=False) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson; charset=utf-8")


# ---------------- conversations ----------------

@app.get("/conversations", response_model=list[ConversationOut], tags=["chat"])
def list_conversations(project_id: str | None = Query(None, description="Only this project")) -> list[dict]:
    return db.list_conversations(project_id)


@app.get("/search", response_model=list[SearchResult], tags=["chat"])
def search(q: str = Query(..., min_length=1, max_length=200), limit: int = Query(30, ge=1, le=100)) -> list[dict]:
    """Find conversations by title or message text."""
    return db.search_conversations(q, limit)


@app.get("/conversations/{conv_id}", response_model=ConversationDetail, tags=["chat"])
def get_conversation(conv_id: str) -> dict:
    conv = db.get_conversation(conv_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found.")
    return {**conv, "messages": db.get_messages(conv_id)}


@app.patch("/conversations/{conv_id}", response_model=ConversationOut, tags=["chat"])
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
        raise HTTPException(400, str(exc)) from exc


@app.delete("/conversations/{conv_id}", tags=["chat"])
def delete_conversation(conv_id: str) -> dict:
    if db.get_conversation(conv_id) is None:
        raise HTTPException(404, "Conversation not found.")
    db.delete_conversation(conv_id)
    return {"deleted": conv_id}


# ---------------- projects ----------------

@app.get("/projects", response_model=list[ProjectOut], tags=["projects"])
def list_projects() -> list[dict]:
    return db.list_projects()


@app.post("/projects", response_model=ProjectOut, status_code=201, tags=["projects"])
def create_project(body: ProjectCreate) -> dict:
    try:
        return db.create_project(body.name, body.description)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/projects/{project_id}", response_model=ProjectOut, tags=["projects"])
def get_project(project_id: str) -> dict:
    project = db.get_project(project_id)
    if project is None:
        raise HTTPException(404, "Project not found.")
    return project


@app.patch("/projects/{project_id}", response_model=ProjectOut, tags=["projects"])
def update_project(project_id: str, body: ProjectUpdate) -> dict:
    if db.get_project(project_id) is None:
        raise HTTPException(404, "Project not found.")
    fields = body.model_dump(exclude_none=True)
    if not fields:
        return db.get_project(project_id)
    try:
        return db.update_project(project_id, **fields)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/projects/{project_id}", tags=["projects"])
def delete_project(project_id: str) -> dict:
    """Deletes the project only; its conversations are kept."""
    if db.get_project(project_id) is None:
        raise HTTPException(404, "Project not found.")
    db.delete_project(project_id)
    return {"deleted": project_id}
