"""Observe node: integrates tool results into ContextManager and advances loop state."""

from ..harness import AgentHarness
from ..state import AgentState, TraceStep


def observe_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Record the newest ToolResult into ContextManager and update mode & iteration."""
    state.iteration += 1
    if not state.observations:
        return state

    latest = state.observations[-1]
    harness.context.add_observation(latest)

    if any(obs.ok and obs.urls for obs in state.observations):
        state.agent_mode = "web"
    elif state.observations:
        state.agent_mode = "agent"

    if latest.ok:
        detail = (
            f"Observed {len(latest.hits)} document hit(s)."
            if latest.hits
            else f"Observed {len(latest.sources)} web source(s)."
            if latest.sources
            else f"Observed output from {latest.tool}."
        )
    else:
        detail = f"Observed error from {latest.tool}: {latest.error}"

    state.trace.append(
        TraceStep(
            node="observe",
            stage="observing",
            mode=state.agent_mode,
            detail=detail,
            tool=latest.tool,
            urls=latest.urls,
        )
    )
    return state
