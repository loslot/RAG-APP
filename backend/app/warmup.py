"""Model warm-up helper run in the background on startup or model change."""

import logging
import threading

from . import embeddings
from .llm import get_llm

log = logging.getLogger("rag")


def warmup_models() -> None:
    """Load both models into memory so the first question doesn't wait ~13 s."""
    for name, load in (("embeddings", embeddings.warmup), ("LLM", lambda: get_llm().warmup())):
        try:
            load()
            log.info("Warm-up: %s model loaded", name)
        except Exception as exc:  # Ollama not running yet: the first question will load it
            log.warning("Warm-up of %s model skipped: %s", name, exc)


def start_warmup() -> None:
    """Run warm-up in a daemon thread so requests aren't blocked."""
    threading.Thread(target=warmup_models, daemon=True).start()
