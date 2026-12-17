"""Planner node: loads memory, inspects available tools, and sets initial route."""

from ..harness import AgentHarness
from ..loop.controller import (
    compute_actionable_tools,
    looks_like_code_question,
    looks_like_math_question,
)
from ..memory.conversation import load_conversation_history
from ..state import AgentState, TraceStep


def planner_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Initialize conversation context and classify whether tools should run immediately."""
    if not state.history and state.config.history_turns:
        state.history = load_conversation_history(
            state.conversation_id,
            state.config.history_turns,
            state.config.history_token_budget,
        )

    state.actionable_tools_available = compute_actionable_tools(state, harness.registry)

    if state.requested_mode == "rag" or not state.config.enabled:
        state.needs_react = False
        state.agent_mode = "rag"
        detail = "Direct RAG mode selected."
    elif state.requested_mode == "agent":
        state.needs_react = True
        state.agent_mode = "agent"
        detail = "Agent mode selected; starting with document retrieval."
    elif looks_like_math_question(state.question) or looks_like_code_question(state.question):
        state.needs_react = True
        state.agent_mode = "agent"
        detail = "Detected calculation or code analysis task; enabling agent tools."
    else:
        state.needs_react = False
        state.agent_mode = "rag"
        detail = "Auto mode: trying fast RAG retrieval first."

    state.trace.append(
        TraceStep(
            node="planner",
            stage="planning",
            mode=state.agent_mode,
            detail=detail,
        )
    )
    return state
