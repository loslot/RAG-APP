"""
FastAPI app entry point: lifespan, CORS, and router registration.

Run (from backend/):   uvicorn app.main:app --reload
Interactive docs:      http://localhost:8000/docs
"""

import logging
import os
import signal
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db, ollama_client
from .config import get_settings
from .routers import api_router
from .warmup import start_warmup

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
        start_warmup()
    yield
    if s.ollama_manage:
        ollama_client.stop_server()


app = FastAPI(title="Personal RAG (Khmer + English)", version="1.0.0", lifespan=lifespan)

# CORS lets the Next.js site (another "origin": localhost:3000) call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
