"""Loop controller: decides whether to continue tool calling, answer, or stop."""

import re
from typing import Literal
import uuid

from ...rag.prompts import looks_like_code
from ...vectorstore import count_chunks
from ..memory.context import ContextManager
from ..state import AgentDecision, AgentState, ToolCall
from ..tools.registry import ToolRegistry
from .stopping import StopController, canonical_call_key

_FENCE_BLOCK_RE = re.compile(r"```(?:[\w+#.-]*)\n([\s\S]*?)```")
_MATH_EXPR_RE = re.compile(
    r"(?:(?:sqrt|ceil|floor|round|abs|sin|cos|tan|log10|log|exp|pow|min|max)\s*\([^)]+\)"
    r"|(?:\d+(?:\.\d+)?\s*(?:\*\*|[+\-*/%^])\s*\d+(?:\.\d+)?(?:\s*(?:\*\*|[+\-*/%^])\s*\d+(?:\.\d+)?)*))"
)
_CODE_WORDS_RE = re.compile(
    r"\b(?:syntax|ast|import|function|class|analyze\s+(?:this|the)\s+code|debug\s+this)\b",
    re.I,
)


def extract_math_expression(question: str) -> str | None:
    """Extract a standalone math expression from a question, if clearly present."""
    stripped = question.strip().rstrip("?.! ")
    # Avoid matching dates like 2024-01-15 or version ranges
    if re.fullmatch(r"\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?", stripped):
        return None
    m = _MATH_EXPR_RE.search(question)
    if not m:
        return None
    candidate = m.group(0).strip()
    # Skip simple hyphenated numbers like "1990-2000" unless another operator or keyword appears
    if re.fullmatch(r"\d+\s*-\s*\d+", candidate) and not re.search(
        r"\b(?:calculate|compute|what\s+is|equals?|minus|subtract|sum|math)\b", question, re.I
    ):
        return None
    return candidate


def extract_code_snippet(question: str) -> str | None:
    """Extract fenced or multi-line code snippet from a question, if present."""
    m = _FENCE_BLOCK_RE.search(question)
    if m and m.group(1).strip():
        return m.group(1).strip()
    if looks_like_code(question):
        return question.strip()
    return None


def looks_like_math_question(question: str) -> bool:
    return extract_math_expression(question) is not None


def looks_like_code_question(question: str) -> bool:
    return extract_code_snippet(question) is not None and bool(
        _CODE_WORDS_RE.search(question) or "```" in question or looks_like_code(question)
    )


def has_indexed_documents(doc_ids: list[str] | None = None) -> bool:
    """Return True if ChromaDB has at least one indexed chunk in the target scope."""
    if doc_ids:
        return any(count_chunks(d) > 0 for d in doc_ids)
    return count_chunks() > 0


def compute_actionable_tools(state: AgentState, registry: ToolRegistry) -> bool:
    """Determine whether at least one tool can meaningfully act on this request."""
    if registry.is_available("rag_search", state.config.allow_web_search) and has_indexed_documents(
        state.doc_ids
    ):
        return True
    if registry.is_available("search_knowledge", state.config.allow_web_search):
        return True
    if registry.is_available("calculator") and looks_like_math_question(state.question):
        return True
    if registry.is_available("code_analyzer") and looks_like_code_question(state.question):
        return True
    return False


def _new_call(tool: str, arguments: dict, thought: str) -> ToolCall:
    return ToolCall(id=uuid.uuid4().hex[:8], tool=tool, arguments=arguments, thought=thought)


def suggest_fallback_tool(
    state: AgentState, registry: ToolRegistry, context: ContextManager
) -> ToolCall | None:
    """
    Pick the next untried recovery tool when the LLM exits prematurely or stalls.
    Prevents premature 'I don't know' while respecting registry and duplicate guards.
    """
    used_tools = {obs.tool for obs in state.observations}

    if registry.is_available("calculator") and "calculator" not in used_tools:
        if expr := extract_math_expression(state.question):
            call = _new_call("calculator", {"expression": expr}, "Evaluate math expression in question.")
            if canonical_call_key(call.tool, call.arguments) not in state.seen_calls:
                return call

    if registry.is_available("code_analyzer") and "code_analyzer" not in used_tools:
        if snippet := extract_code_snippet(state.question):
            call = _new_call(
                "code_analyzer",
                {"code": snippet, "language": "auto"},
                "Analyze code snippet statically.",
            )
            if canonical_call_key(call.tool, call.arguments) not in state.seen_calls:
                return call

    if registry.is_available("rag_search") and has_indexed_documents(state.doc_ids):
        broad_ran = any(
            obs.tool == "rag_search" and obs.arguments.get("broaden") is True
            for obs in state.observations
        )
        if not broad_ran:
            args = {
                "query": state.search_text,
                "top_k": max(state.top_k or state.config.top_k, 8),
                "broaden": True,
            }
            call = _new_call(
                "rag_search",
                args,
                "Broaden document retrieval before concluding documents lack the answer.",
            )
            if canonical_call_key(call.tool, call.arguments) not in state.seen_calls:
                return call

    if (
        registry.is_available("search_knowledge", allow_web=state.config.allow_web_search)
        and "search_knowledge" not in used_tools
    ):
        args = {
            "query": state.search_text,
            "max_results": state.config.web_max_results,
        }
        call = _new_call(
            "search_knowledge",
            args,
            "Search approved public web sources since document evidence is insufficient.",
        )
        if canonical_call_key(call.tool, call.arguments) not in state.seen_calls:
            return call

    return None


class LoopController:
    """Coordinates continue, tool-retry, answer, and stop decisions for ReAct."""

    def __init__(self, stop_controller: StopController | None = None) -> None:
        self.stop = stop_controller or StopController()

    def evaluate_decision(
        self,
        state: AgentState,
        decision: AgentDecision,
        registry: ToolRegistry,
        context: ContextManager,
    ) -> tuple[Literal["tool", "answer", "idk"], ToolCall | None, str | None]:
        """
        Decide the next workflow transition from the LLM's AgentDecision.
        Returns (route, pending_tool_call, stop_reason).
        """
        budget = self.stop.check_budget(state)
        if budget.should_stop:
            return ("answer" if context.has_evidence else "idk", None, budget.reason)

        if decision.action == "tool" and decision.tool:
            call = _new_call(decision.tool, decision.arguments or {}, decision.thought)
            dup = self.stop.check_repeated_call(state, call)
            self.stop.record_call(state, call)
            if dup.reason in ("duplicate_call", "repeated_tool_call"):
                # Don't execute identical calls twice; try an untried recovery tool if safe.
                fallback = suggest_fallback_tool(state, registry, context)
                if fallback is not None and not dup.should_stop:
                    self.stop.record_call(state, fallback)
                    return ("tool", fallback, None)
                return (
                    "answer" if context.has_evidence else "idk",
                    None,
                    "repeated_tool_call",
                )
            return ("tool", call, None)

        if decision.action == "answer":
            if context.has_evidence and not (
                state.needs_react and not state.observations and not state.retried_from_idk
            ):
                return ("answer", None, "answered")
            # Guard against claiming an answer without verified/fresh tool evidence.
            if not state.retried_from_idk:
                fallback = suggest_fallback_tool(state, registry, context)
                if fallback is not None:
                    state.retried_from_idk = True
                    self.stop.record_call(state, fallback)
                    return ("tool", fallback, None)
            if context.has_evidence:
                return ("answer", None, "answered")
            return ("idk", None, "no_evidence")

        # decision.action == "idk": prevent premature IDK when recovery tools remain.
        if not state.retried_from_idk:
            fallback = suggest_fallback_tool(state, registry, context)
            if fallback is not None:
                state.retried_from_idk = True
                self.stop.record_call(state, fallback)
                return ("tool", fallback, None)
        return ("idk", None, "no_evidence")
