"""
One shared Ollama client + friendly error messages.

Ollama is a local server (default http://localhost:11434) that runs models.
Common problems and the message we show:
- server not running      -> "start it with `ollama serve`"
- model not downloaded    -> "run `ollama pull <model>`"
"""

from functools import lru_cache

import httpx
import ollama

from .config import get_settings


class OllamaUnavailable(RuntimeError):
    """Raised with a message that tells the user how to fix the problem."""


@lru_cache
def get_ollama() -> ollama.Client:
    s = get_settings()
    return ollama.Client(host=s.ollama_base_url, timeout=s.llm_timeout_s)


def explain_ollama_error(exc: Exception, model: str) -> OllamaUnavailable:
    """Turn a raw ollama/httpx exception into a clear, actionable message."""
    url = get_settings().ollama_base_url
    if isinstance(exc, (ConnectionError, httpx.ConnectError)):
        return OllamaUnavailable(
            f"Cannot reach Ollama at {url}. Is it running? Start it with `ollama serve`."
        )
    if isinstance(exc, ollama.ResponseError) and exc.status_code == 404:
        return OllamaUnavailable(f"Model '{model}' is not downloaded. Run: ollama pull {model}")
    if isinstance(exc, httpx.TimeoutException):
        return OllamaUnavailable(f"Ollama timed out while using '{model}'.")
    return OllamaUnavailable(f"Ollama error with model '{model}': {exc}")
