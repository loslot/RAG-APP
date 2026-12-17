"""ReAct (Reason -> Act -> Observe) decision parser and loop step logic."""

from collections.abc import Callable
import json
import re
from typing import Any

from ...llm import strip_think
from ...rag.prompts import is_idk
from ..memory.context import ContextManager
from ..prompts import build_react_messages
from ..state import AgentDecision, AgentState
from ..tools.registry import ToolRegistry

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", re.I)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract the first valid JSON object from raw model text."""
    cleaned = strip_think(text)
    if not cleaned:
        return None

    for match in _JSON_FENCE_RE.finditer(cleaned):
        try:
            obj = json.loads(match.group(1))
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass

    decoder = json.JSONDecoder()
    for idx, ch in enumerate(cleaned):
        if ch != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(cleaned[idx:])
            if isinstance(obj, dict):
                return obj
        except ValueError:
            continue
    return None


def parse_react_decision(raw_text: str) -> AgentDecision:
    """
    Parse one structured ReAct JSON decision from LLM output.
    Raises ValueError if no valid JSON decision structure is found.
    """
    obj = _extract_json_object(raw_text)
    if obj is None:
        raise ValueError("No valid JSON object found in ReAct response.")

    thought = str(obj.get("thought") or "").strip()
    tool = obj.get("tool") or obj.get("tool_name")
    action = str(obj.get("action") or "").strip().lower()
    args = obj.get("arguments")
    if args is None:
        args = obj.get("args") or {}

    if isinstance(tool, str) and tool.strip() and tool.strip().lower() not in ("none", "null"):
        if not isinstance(args, dict):
            args = {}
        return AgentDecision(
            thought=thought or f"Use tool {tool.strip()}",
            action="tool",
            tool=tool.strip(),
            arguments=args,
        )

    if action in ("answer", "final", "respond"):
        answer = obj.get("answer")
        return AgentDecision(
            thought=thought or "Sufficient evidence gathered.",
            action="answer",
            answer=str(answer).strip() if isinstance(answer, str) and answer.strip() else None,
        )

    if action == "idk":
        return AgentDecision(thought=thought or "No evidence available.", action="idk")

    if isinstance(obj.get("answer"), str) and obj["answer"].strip():
        return AgentDecision(
            thought=thought or "Provide answer.",
            action="answer",
            answer=obj["answer"].strip(),
        )

    raise ValueError(f"Unrecognized ReAct decision keys: {sorted(obj.keys())}")


def reason_step(
    state: AgentState,
    context: ContextManager,
    registry: ToolRegistry,
    generate_fn: Callable[[str, list[dict[str, str]]], str],
) -> AgentDecision:
    """Execute one ReAct Reason+Select turn with graceful fallback on unparseable output."""
    tools_desc = registry.describe_for_prompt(allow_web=state.config.allow_web_search)
    system, messages = build_react_messages(
        question=state.question,
        history=state.history,
        observations_text=context.format_observations_for_react(),
        tools_description=tools_desc,
        iteration=state.iteration,
        max_iterations=state.config.max_iterations,
    )
    raw = generate_fn(system, messages)
    try:
        return parse_react_decision(raw)
    except ValueError:
        cleaned = strip_think(raw)
        if not cleaned or is_idk(cleaned):
            return AgentDecision(
                thought="Model did not emit structured JSON and expressed uncertainty.",
                action="idk",
            )
        if context.has_evidence:
            return AgentDecision(
                thought="Model wrote a direct prose response using gathered evidence.",
                action="answer",
                answer=cleaned,
            )
        return AgentDecision(
            thought="Model output was not structured JSON; triggering recovery check.",
            action="idk",
        )
