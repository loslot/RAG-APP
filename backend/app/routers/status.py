"""Status endpoints: health check and frontend capability config."""

from fastapi import APIRouter

from .. import ollama_client, vectorstore
from ..agent.tools import build_default_registry
from ..config import get_settings
from ..loaders import SUPPORTED_EXTENSIONS

router = APIRouter(tags=["status"])


@router.get("/health")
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
        installed = [m.model for m in ollama_client.get_ollama().list().models]
        info["ollama"] = "ok"
        info["missing_models"] = [
            m
            for m in {s.embed_model, *([s.ollama_model] if s.llm_provider == "ollama" else [])}
            if not any(i == m or i.startswith(m + ":") for i in installed)
        ]
    except Exception as exc:
        info["ollama"] = f"unreachable: {exc}"
    return info


@router.get("/config")
def config() -> dict:
    s = get_settings()
    reg = build_default_registry()
    return {
        "supported_extensions": SUPPORTED_EXTENSIONS,
        "max_upload_mb": s.max_upload_mb,
        "llm_provider": s.llm_provider,
        "agent_enabled": s.agent_enabled,
        "agent_web_search": s.agent_web_search,
        "agent_tools": [t.name for t in reg.available_tools(allow_web=s.agent_web_search)] if s.agent_enabled else [],
    }
