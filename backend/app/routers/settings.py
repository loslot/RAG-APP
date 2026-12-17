"""Model settings endpoints (Settings dialog in the UI)."""

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from .. import ollama_client
from ..config import Settings, get_settings, reset_overrides, save_overrides
from ..llm import get_llm
from ..schemas import ModelSettings, ModelSettingsOut, ModelSettingsUpdate
from ..warmup import start_warmup

router = APIRouter(prefix="/settings", tags=["settings"])

CLAUDE_MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
EMBEDDING_FAMILIES = {"bert", "nomic-bert", "xlm-roberta"}


def _model_values(s: Settings) -> ModelSettings:
    return ModelSettings(**{f: getattr(s, f) for f in ModelSettings.model_fields})


def _model_settings_out() -> ModelSettingsOut:
    s = get_settings()
    ollama_models: list[str] = []
    ollama_error = None
    try:
        for m in ollama_client.get_ollama().list().models:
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
        start_warmup()


@router.get("/model", response_model=ModelSettingsOut)
def get_model_settings() -> ModelSettingsOut:
    return _model_settings_out()


@router.put("/model", response_model=ModelSettingsOut)
def update_model_settings(update: ModelSettingsUpdate) -> ModelSettingsOut:
    changes = update.model_dump(exclude_none=True)
    try:
        save_overrides(changes)
    except ValidationError as exc:
        raise HTTPException(
            400, "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        ) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    _after_model_change()
    return _model_settings_out()


@router.delete("/model", response_model=ModelSettingsOut)
def reset_model_settings() -> ModelSettingsOut:
    reset_overrides()
    _after_model_change()
    return _model_settings_out()
