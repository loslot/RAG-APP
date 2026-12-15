"""
One shared Ollama client + friendly error messages.

Ollama is a local server (default http://localhost:11434) that runs models.
Common problems and the message we show:
- server not running      -> "start it with `ollama serve`"
- model not downloaded    -> "run `ollama pull <model>`"
"""

import logging
import os
import shutil
import subprocess
import time
from functools import lru_cache
from urllib.parse import urlparse

import httpx
import ollama

from .config import get_settings

log = logging.getLogger("rag.ollama")

# The `ollama serve` process this backend started (None if Ollama was already running).
_server: subprocess.Popen | None = None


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


# ---------------- Lifecycle (backend start/stop) ----------------

def _is_up() -> bool:
    try:
        httpx.get(get_settings().ollama_base_url, timeout=1)
        return True
    except httpx.HTTPError:
        return False


def start_server() -> None:
    """Start `ollama serve` if it isn't running on this machine already."""
    global _server
    url = get_settings().ollama_base_url
    if _is_up() or urlparse(url).hostname not in ("localhost", "127.0.0.1", "::1"):
        return
    exe = shutil.which("ollama")
    if not exe:
        log.warning("Ollama is not running and the `ollama` command was not found.")
        return
    env = os.environ.copy()
    env.setdefault("OLLAMA_HOST", urlparse(url).netloc)
    # Reuse the models of the system install (Arch/Linux package) if there are any.
    if "OLLAMA_MODELS" not in env and os.path.isdir("/var/lib/ollama/blobs"):
        env["OLLAMA_MODELS"] = "/var/lib/ollama"
        env.setdefault("OLLAMA_NOPRUNE", "1")  # that folder is read-only for us
    _server = subprocess.Popen(
        [exe, "serve"], env=env, start_new_session=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(50):  # wait up to ~10 s
        if _is_up():
            log.info("Started `ollama serve` (pid %s)", _server.pid)
            return
        time.sleep(0.2)
    log.warning("Started `ollama serve` but it is not answering yet.")


def stop_server() -> None:
    """Unload all models (frees RAM/VRAM), then stop `ollama serve` if we started it."""
    global _server
    try:
        client = get_ollama()
        for m in client.ps().models:
            client.generate(model=m.model, prompt="", keep_alive=0)
            log.info("Unloaded Ollama model %s", m.model)
    except Exception as exc:
        log.warning("Could not unload Ollama models: %s", exc)
    if _server is not None:
        _server.terminate()
        try:
            _server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _server.kill()
        log.info("Stopped `ollama serve`")
        _server = None
