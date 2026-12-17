"""
Application settings, loaded from environment variables / the `.env` file.

pydantic-settings reads each field below from an env var with the same name
(case-insensitive), e.g. CHUNK_SIZE=1000 in .env overrides `chunk_size`.
Values are validated and converted to the right type automatically.
"""

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ folder (this file lives in backend/app/config.py)
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",  # .env may contain Khmer text
        extra="ignore",  # ignore unknown keys instead of crashing
    )

    # --- Storage ---
    data_dir: Path = Field(
        default=BACKEND_DIR / "data",
        description="Folder for uploaded files, the Chroma DB and the SQLite DB.",
    )
    max_upload_mb: int = Field(default=500, gt=0)

    # --- Chunking (Phase 1) ---
    chunk_size: int = Field(default=800, gt=0, description="Max characters per chunk.")
    chunk_overlap: int = Field(default=120, ge=0)

    # --- Ollama (Phases 2-3) ---
    ollama_base_url: str = "http://localhost:11434"
    # Tie Ollama to the backend's life: start `ollama serve` if it isn't running,
    # and on shutdown unload the models (and stop the server if we started it).
    ollama_manage: bool = True
    embed_model: str = "bge-m3"
    embed_batch_size: int = Field(default=16, gt=0)

    # --- Retrieval (Phase 3) ---
    top_k: int = Field(default=5, gt=0, le=50, description="How many chunks to retrieve.")
    min_score: float = Field(
        default=0.35,
        ge=0.0,
        le=1.0,
        description="Chunks with cosine similarity below this are ignored.",
    )
    score_margin: float = Field(
        default=0.15,
        ge=0.0,
        le=1.0,
        description="Also drop chunks scoring this much below the best chunk (less noise, shorter prompt).",
    )
    context_token_budget: int = Field(
        default=1500,
        gt=0,
        description=(
            "Approx. tokens of retrieved text sent to the LLM. On CPU the model reads "
            "~60 tokens/s, so this caps the wait. Khmer costs ~1.2 tokens per character."
        ),
    )

    # --- LLM (Phases 3 + 5) ---
    llm_provider: Literal["ollama", "claude"] = "ollama"
    ollama_model: str = "qwen3:4b-instruct-2507-q4_K_M"
    # Hidden reasoning: None = auto (off for "-instruct" models, which never think).
    ollama_think: bool | None = None
    # Extra tokens the model may spend on hidden reasoning (only when thinking)
    ollama_think_tokens: int = Field(default=2048, ge=0)
    # Keep models in memory between questions. Loading them again costs ~10 s on CPU.
    ollama_keep_alive: str = "60m"
    ollama_num_ctx: int = Field(default=8192, ge=2048, description="LLM context window (tokens).")
    warmup: bool = Field(default=True, description="Load the models when the server starts.")
    anthropic_api_key: SecretStr | None = None  # SecretStr hides it in logs/repr
    claude_model: str = "claude-haiku-5-5"
    llm_temperature: float = Field(default=0.2, ge=0.0, le=1.0)
    llm_max_tokens: int = Field(default=1024, gt=0)
    llm_timeout_s: float = Field(default=300.0, gt=0)

    # --- Agent Harness + ReAct Loop ---
    agent_enabled: bool = Field(
        default=True,
        description="Enable ReAct tool-calling fallback when initial RAG context is insufficient.",
    )
    agent_max_iterations: int = Field(default=6, ge=1, le=8)
    agent_tool_timeout_s: float = Field(default=15.0, gt=0)
    agent_total_timeout_s: float = Field(default=200.0, gt=0)
    agent_max_tool_output: int = Field(default=4000, ge=500, le=20000)
    agent_web_search: bool = Field(
        default=True,
        description="Allow the optional search_knowledge web tool when local docs lack the answer.",
    )
    agent_web_max_results: int = Field(default=4, ge=1, le=8)

    # --- Chat history (Phase 8) ---
    history_turns: int = Field(
        default=3, ge=0, description="Previous Q&A pairs sent to the LLM as context."
    )
    history_token_budget: int = Field(
        default=500, ge=0, description="Approx. tokens of chat history sent to the LLM."
    )

    # --- Extra loaders (Phase 7) ---
    ocr_languages: str = "khm+eng"  # Tesseract language codes
    whisper_model: str = "small"  # tiny | base | small | medium | large-v3
    whisper_device: str = "auto"  # auto | cpu | cuda
    transcript_window_s: int = Field(
        default=60, gt=0, description="Group transcript into windows of N seconds."
    )

    # --- API ---
    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"CHUNK_OVERLAP ({self.chunk_overlap}) must be smaller than "
                f"CHUNK_SIZE ({self.chunk_size})."
            )
        # Make relative paths in .env (e.g. DATA_DIR=./data) relative to backend/
        if not self.data_dir.is_absolute():
            self.data_dir = (BACKEND_DIR / self.data_dir).resolve()
        return self

    @property
    def ollama_thinks(self) -> bool:
        if self.ollama_think is not None:
            return self.ollama_think
        return "instruct" not in self.ollama_model.lower()

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "app.db"


# ---------------- Model settings changed from the web UI ----------------
#
# The Settings dialog can change a few model options at runtime. They are
# saved to data/model_settings.json and override .env. Priority:
#   UI overrides  >  environment / .env  >  defaults above

UI_EDITABLE = (
    "llm_provider",
    "ollama_model",
    "claude_model",
    "llm_temperature",
    "llm_max_tokens",
    "top_k",
    "context_token_budget",
)

log = logging.getLogger("rag")


def _overrides_path(data_dir: Path) -> Path:
    return data_dir / "model_settings.json"


def load_overrides(data_dir: Path) -> dict:
    path = _overrides_path(data_dir)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("Ignoring unreadable %s: %s", path, exc)
        return {}
    return {k: v for k, v in raw.items() if k in UI_EDITABLE} if isinstance(raw, dict) else {}


def save_overrides(changes: dict) -> Settings:
    """
    Validate + save model settings from the UI and return the new Settings.
    Raises pydantic.ValidationError for bad values (nothing is saved then).
    """
    unknown = set(changes) - set(UI_EDITABLE)
    if unknown:
        raise ValueError(f"These settings cannot be changed from the UI: {sorted(unknown)}")
    data_dir = Settings().data_dir
    merged = {**load_overrides(data_dir), **changes}
    new = Settings(**merged)  # validates; init values beat .env
    path = _overrides_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    get_settings.cache_clear()
    return new


def reset_overrides() -> None:
    """Forget UI changes: go back to .env / defaults."""
    _overrides_path(Settings().data_dir).unlink(missing_ok=True)
    get_settings.cache_clear()


@lru_cache
def get_settings() -> Settings:
    """Return one shared Settings object (created on first call, then cached)."""
    base = Settings()
    overrides = load_overrides(base.data_dir)
    if not overrides:
        return base
    try:
        return Settings(**overrides)
    except ValueError as exc:  # e.g. a value made invalid by an .env change
        log.warning("Ignoring invalid model settings from the UI: %s", exc)
        return base
