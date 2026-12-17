"""Safety guard and bounded tool executor (validation, timeout, output cap)."""

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from ..state import ToolCall, ToolResult
from .registry import ToolContext, ToolRegistry, ToolSpec


class SafetyError(ValueError):
    """Raised when a requested tool call violates harness safety policy."""


class SafetyGuard:
    """Validates tool availability and argument schemas before execution."""

    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry

    def authorize(self, call: ToolCall, ctx: ToolContext) -> tuple[ToolSpec, Any]:
        spec = self.registry.get(call.tool)
        if spec is None:
            raise SafetyError(f"Tool '{call.tool}' is not registered.")
        if spec.requires_web and not ctx.allow_web_search:
            raise SafetyError(f"Tool '{call.tool}' is disabled (web search is off).")
        if not isinstance(call.arguments, dict):
            raise SafetyError("Tool arguments must be a JSON object.")
        try:
            validated = spec.args_schema.model_validate(call.arguments)
        except ValidationError as exc:
            details = "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()
            )
            raise SafetyError(f"Invalid arguments for '{call.tool}': {details}") from exc
        return spec, validated


class ToolExecutor:
    """Executes registered tools safely with timeout and output-size enforcement."""

    def __init__(self, registry: ToolRegistry, guard: SafetyGuard | None = None) -> None:
        self.registry = registry
        self.guard = guard or SafetyGuard(registry)

    def execute(self, call: ToolCall, ctx: ToolContext) -> ToolResult:
        started = perf_counter()
        try:
            spec, validated_args = self.guard.authorize(call, ctx)
        except SafetyError as exc:
            return ToolResult(
                call_id=call.id,
                tool=call.tool,
                arguments=call.arguments if isinstance(call.arguments, dict) else {},
                ok=False,
                output="",
                error=str(exc),
                duration_ms=int((perf_counter() - started) * 1000),
            )

        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(spec.handler, validated_args, ctx)
        try:
            outcome = future.result(timeout=ctx.timeout_s)
        except FuturesTimeoutError:
            future.cancel()
            return ToolResult(
                call_id=call.id,
                tool=call.tool,
                arguments=validated_args.model_dump(),
                ok=False,
                output="",
                error=f"Tool '{call.tool}' timed out after {ctx.timeout_s:.1f}s.",
                duration_ms=int((perf_counter() - started) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                call_id=call.id,
                tool=call.tool,
                arguments=validated_args.model_dump(),
                ok=False,
                output="",
                error=f"Tool '{call.tool}' failed: {exc}",
                duration_ms=int((perf_counter() - started) * 1000),
            )
        finally:
            # Never block waiting for a timed-out worker thread to exit.
            pool.shutdown(wait=False, cancel_futures=True)

        text = outcome.output or ""
        truncated = False
        if len(text) > ctx.max_output_chars:
            text = text[: ctx.max_output_chars].rstrip() + "\n... [output truncated]"
            truncated = True

        return ToolResult(
            call_id=call.id,
            tool=call.tool,
            arguments=validated_args.model_dump(),
            ok=True,
            output=text,
            sources=outcome.sources,
            hits=outcome.hits,
            evidence_texts=outcome.evidence_texts,
            urls=outcome.urls,
            truncated=truncated,
            duration_ms=int((perf_counter() - started) * 1000),
        )
