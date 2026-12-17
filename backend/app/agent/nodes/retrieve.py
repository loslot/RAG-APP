"""Retrieve node: queries existing ChromaDB RAG pipeline before deciding on ReAct."""

from ... import rag
from ..harness import AgentHarness
from ..state import AgentState, TraceStep


def retrieve_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Search the existing vectorstore pipeline and evaluate initial evidence."""
    top_k = state.top_k or state.config.top_k
    hits = rag.retrieve(state.search_text, state.history, top_k, state.doc_ids)
    state.initial_hits = hits
    if hits:
        harness.context.add_hits(hits)

    if state.requested_mode == "agent":
        state.needs_react = True
        state.agent_mode = "agent"
    elif state.requested_mode == "rag" or not state.config.enabled:
        state.needs_react = False
        state.agent_mode = "rag"
    elif not hits and state.actionable_tools_available:
        # Prevent premature "I don't know": let ReAct reformulate, broaden, or use tools.
        state.needs_react = True
        state.agent_mode = "agent"

    detail = (
        f"Retrieved {len(hits)} passage(s) from documents."
        if hits
        else "No high-confidence document passages found on initial retrieval."
    )
    if state.needs_react and not hits:
        detail += " Escalating to ReAct agent tools."

    state.trace.append(
        TraceStep(
            node="retrieve",
            stage="retrieving",
            mode=state.agent_mode,
            detail=detail,
            tool="rag_search",
            query=state.search_text,
        )
    )
    return state
