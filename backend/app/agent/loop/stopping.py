"""Stop conditions and loop-budget controller for the ReAct agent."""

from dataclasses import dataclass
import json
import re
from typing import Any

from ..state import AgentState, ToolCall


@dataclass(frozen=True)
class StopDecision:
    should_stop: bool
    reason: str | None = None
    detail: str = ""


def _normalize_value(value: Any) -> Any:
    if isinstance(value, str):
        return re.sub(r"\s+", " ", value).strip()
    if isinstance(value, dict):
        return {k: _normalize_value(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return [_normalize_value(v) for v in value]
    return value


def canonical_call_key(tool: str, arguments: dict[str, Any]) -> str:
    """Create a deterministic key to detect identical repeated tool calls."""
    normalized = _normalize_value(arguments or {})
    return f"{tool}:{json.dumps(normalized, sort_keys=True, ensure_ascii=False)}"


class StopController:
    """Enforces max iterations, total execution timeout, and duplicate-call guards."""

    def check_budget(self, state: AgentState) -> StopDecision:
        if state.iteration >= state.config.max_iterations:
            return StopDecision(
                should_stop=True,
                reason="max_iterations",
                detail=f"Reached maximum of {state.config.max_iterations} tool iterations.",
            )
        if state.elapsed_s() >= state.config.total_timeout_s:
            return StopDecision(
                should_stop=True,
                reason="timeout",
                detail=f"Reached total agent timeout of {state.config.total_timeout_s:.0f}s.",
            )
        return StopDecision(should_stop=False)

    def call_count(self, state: AgentState, call: ToolCall) -> int:
        return state.seen_calls.get(canonical_call_key(call.tool, call.arguments), 0)

    def is_duplicate(self, state: AgentState, call: ToolCall) -> bool:
        return self.call_count(state, call) >= 1

    def record_call(self, state: AgentState, call: ToolCall) -> int:
        key = canonical_call_key(call.tool, call.arguments)
        count = state.seen_calls.get(key, 0) + 1
        state.seen_calls[key] = count
        return count

    def check_repeated_call(self, state: AgentState, call: ToolCall) -> StopDecision:
        count = self.call_count(state, call)
        if count >= state.config.max_repeated_calls:
            return StopDecision(
                should_stop=True,
                reason="repeated_tool_call",
                detail=f"Blocked repeated identical call to '{call.tool}'.",
            )
        if count >= 1:
            return StopDecision(
                should_stop=False,
                reason="duplicate_call",
                detail=f"Tool '{call.tool}' with the same arguments already ran.",
            )
        return StopDecision(should_stop=False)
