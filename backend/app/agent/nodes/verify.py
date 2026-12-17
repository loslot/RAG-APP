"""Verify node: validates citations, checks premature IDK, and finalizes answer."""

from ..harness import AgentHarness
from ..state import AgentState, TraceStep


def verify_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Validate draft answer against ContextManager evidence and escalate if needed."""
    cleaned, cited, verification = harness.validator.validate(
        state, state.draft_answer, harness.context
    )
    state.verification = verification

    if verification.needs_more_evidence:
        state.needs_react = True
        state.agent_mode = "agent"
        harness.context.add_note(
            "Initial RAG passages were insufficient to answer the question; try another query, broaden=true, or an approved tool."
        )
        state.trace.append(
            TraceStep(
                node="verify",
                stage="verifying",
                mode="agent",
                detail=verification.reason,
            )
        )
        return state

    state.final_answer = cleaned
    state.cited_sources = cited
    state.trace.append(
        TraceStep(
            node="verify",
            stage="verifying",
            mode=state.agent_mode,
            detail=verification.reason,
        )
    )
    return state
