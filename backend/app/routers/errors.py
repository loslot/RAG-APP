"""Shared domain-exception to HTTP error mapping for API routers."""

import logging

from fastapi import HTTPException

from ..llm import LLMError
from ..ollama_client import OllamaUnavailable

log = logging.getLogger("rag")


def http_error(exc: Exception) -> HTTPException:
    """Map domain exceptions to HTTP status codes with clear messages."""
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(400, str(exc))
    if isinstance(exc, (LLMError, OllamaUnavailable)):
        return HTTPException(503, str(exc))  # 503 = a service we depend on is down
    log.exception("Unexpected error")
    return HTTPException(500, f"Unexpected error: {exc}")
