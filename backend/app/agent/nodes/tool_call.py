"""Tool call node: authorizes and executes one tool via AgentHarness.executor."""

from ..harness import AgentHarness
from ..state import AgentState, TraceStep


def tool_call_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Execute `state.pending_call` with SafetyGuard, timeout, and output cap."""
    call = state.pending_call
    state.pending_call = None
    if call is None:
        return state

    result = harness.executor.execute(call, harness.tool_context(state))
    state.observations.append(result)

    query_val = call.arguments.get("query") or call.arguments.get("expression")
    query_str = str(query_val)[:200] if query_val is not None else None
    mode = "web" if result.tool == "search_knowledge" else "agent"
    detail = (
        f"Ran {result.tool} ({result.duration_ms} ms)."
        if result.ok
        else f"Tool {result.tool} failed: {result.error}"
    )
    state.trace.append(
        TraceStep(
            node="tool_call",
            stage="tool_call",
            mode=mode,
            detail=detail,
            tool=result.tool,
            query=query_str,
            urls=result.urls,
        )
    )
    return state
