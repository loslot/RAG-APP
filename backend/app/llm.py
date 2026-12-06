"""
LLM provider switch: Ollama (local, free) or Claude (cloud API, paid).

Both providers implement the same two methods, so rag.py doesn't care which
one is active:
    generate(system, messages) -> full answer string
    stream(system, messages)   -> iterator of text pieces (for live typing)

Choose with LLM_PROVIDER=ollama | claude in .env.

Qwen3 is a "thinking" model. Recent Ollama builds cannot switch its reasoning
off: with think=False the model still reasons, just without <think> tags, so
the reasoning would end up in the answer. For thinking models we request think=True,
which puts the reasoning in a separate field that we ignore, and we also strip
any <think> block that slips into the content, as a safety net.
"-instruct-2507" models never think, so for them think=False (see config).
"""

import re
from collections.abc import Iterator
from functools import lru_cache
from typing import Protocol

from .config import get_settings
from .ollama_client import explain_ollama_error, get_ollama

Message = dict[str, str]  # {"role": "user" | "assistant", "content": "..."}

THINK_RE = re.compile(r"<think>.*?(</think>|$)", re.DOTALL)


class LLMError(RuntimeError):
    """Error with a user-friendly message."""


def strip_think(text: str) -> str:
    """Remove <think>...</think> blocks (also an unclosed one at the end)."""
    return THINK_RE.sub("", text).strip()


class ThinkFilter:
    """
    Streaming version of strip_think. Text arrives in small pieces, and a tag
    like "<think>" may be split across pieces ("<thi" + "nk>"), so we hold
    back a few characters until we know whether they start a tag.
    """

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self.buffer = ""
        self.inside = False
        self.started = False  # used to drop leading whitespace after a think block

    def feed(self, piece: str) -> str:
        self.buffer += piece
        out = []
        while True:
            tag = self.CLOSE if self.inside else self.OPEN
            idx = self.buffer.find(tag)
            if idx != -1:
                if not self.inside:
                    out.append(self.buffer[:idx])
                self.buffer = self.buffer[idx + len(tag):]
                self.inside = not self.inside
                continue
            # No full tag: keep the tail that might be the start of a tag.
            keep = 0
            for k in range(1, len(tag)):
                if self.buffer.endswith(tag[:k]):
                    keep = k
            if not self.inside:
                out.append(self.buffer[: len(self.buffer) - keep])
            self.buffer = self.buffer[len(self.buffer) - keep:]
            break
        return self._trim("".join(out))

    def flush(self) -> str:
        rest = "" if self.inside else self.buffer
        self.buffer = ""
        return self._trim(rest)

    def _trim(self, text: str) -> str:
        if not self.started:
            text = text.lstrip()
            self.started = bool(text)
        return text


class LLMProvider(Protocol):
    name: str
    model: str

    def warmup(self) -> None: ...
    def generate(self, system: str, messages: list[Message]) -> str: ...
    def stream(self, system: str, messages: list[Message]) -> Iterator[str]: ...


# ---------------- Ollama ----------------

class OllamaProvider:
    name = "ollama"

    def __init__(self) -> None:
        s = get_settings()
        self.model = s.ollama_model
        self.think = s.ollama_thinks
        self.keep_alive = s.ollama_keep_alive
        # num_predict counts reasoning tokens too, so leave room for them.
        self.options = {
            "temperature": s.llm_temperature,
            "num_predict": s.llm_max_tokens + (s.ollama_think_tokens if self.think else 0),
            # Must stay the same on every call (incl. warm-up), or Ollama reloads the model.
            "num_ctx": s.ollama_num_ctx,
        }

    def warmup(self) -> None:
        """Load the model into memory now, so the first question isn't slow."""
        get_ollama().generate(
            model=self.model, prompt="", keep_alive=self.keep_alive, options=self.options
        )

    def _call(self, system: str, messages: list[Message], stream: bool):
        try:
            return get_ollama().chat(
                model=self.model,
                messages=[{"role": "system", "content": system}, *messages],
                # Thinking models: reasoning goes to message.thinking, not content.
                # Instruct models never think, so don't ask (saves tokens/time).
                think=self.think,
                stream=stream,
                options=self.options,
                keep_alive=self.keep_alive,
            )
        except Exception as exc:
            raise LLMError(str(explain_ollama_error(exc, self.model))) from exc

    def generate(self, system: str, messages: list[Message]) -> str:
        response = self._call(system, messages, stream=False)
        return strip_think(response.message.content or "")

    def stream(self, system: str, messages: list[Message]) -> Iterator[str]:
        filt = ThinkFilter()
        try:
            for part in self._call(system, messages, stream=True):
                text = filt.feed(part.message.content or "")
                if text:
                    yield text
        except LLMError:
            raise
        except Exception as exc:  # errors can also happen mid-stream
            raise LLMError(str(explain_ollama_error(exc, self.model))) from exc
        if tail := filt.flush():
            yield tail


# ---------------- Claude ----------------

class ClaudeProvider:
    name = "claude"

    def __init__(self) -> None:
        import anthropic  # imported only when Claude is used

        s = get_settings()
        if s.anthropic_api_key is None or not s.anthropic_api_key.get_secret_value():
            raise LLMError("LLM_PROVIDER=claude but ANTHROPIC_API_KEY is not set in .env")
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(
            api_key=s.anthropic_api_key.get_secret_value(), timeout=s.llm_timeout_s
        )
        self.model = s.claude_model
        self.max_tokens = s.llm_max_tokens

    def warmup(self) -> None:
        """Nothing to load: Claude runs in the cloud."""

    def _friendly(self, exc: Exception) -> LLMError:
        a = self._anthropic
        if isinstance(exc, a.AuthenticationError):
            return LLMError("Claude API key is invalid (check ANTHROPIC_API_KEY).")
        if isinstance(exc, a.RateLimitError):
            return LLMError("Claude API rate limit reached. Wait a moment and try again.")
        if isinstance(exc, a.APIConnectionError):
            return LLMError("Cannot reach the Claude API. Check your internet connection.")
        if isinstance(exc, a.APIStatusError):
            return LLMError(f"Claude API error {exc.status_code}: {exc.message}")
        return LLMError(f"Claude error: {exc}")

    def generate(self, system: str, messages: list[Message]) -> str:
        try:
            response = self.client.messages.create(
                model=self.model, max_tokens=self.max_tokens, system=system, messages=messages
            )
        except self._anthropic.AnthropicError as exc:
            raise self._friendly(exc) from exc
        return "".join(b.text for b in response.content if b.type == "text").strip()

    def stream(self, system: str, messages: list[Message]) -> Iterator[str]:
        try:
            with self.client.messages.stream(
                model=self.model, max_tokens=self.max_tokens, system=system, messages=messages
            ) as stream:
                yield from stream.text_stream
        except self._anthropic.AnthropicError as exc:
            raise self._friendly(exc) from exc


@lru_cache
def get_llm() -> LLMProvider:
    """Return the provider chosen in settings (created once)."""
    provider = get_settings().llm_provider
    return ClaudeProvider() if provider == "claude" else OllamaProvider()
