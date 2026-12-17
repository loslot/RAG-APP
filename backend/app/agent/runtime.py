"""Agent execution runtime: entry points for synchronous and streaming requests."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Literal

from .. import db, rag
from .config import load_agent_config
from .graph import build_agent_graph
from .harness import AgentHarness
from .state import AgentState


@dataclass
class AgentRunResult:
    answer: str
    sources: list[dict]
    conversation_id: str | None
    agent_mode: Literal["rag", "agent", "web"] = "rag"
    agent_steps: list[dict] = field(default_factory=list)


def validate_ask(
    question: str,
    conversation_id: str | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
) -> str:
    """Reuse RAG validation so HTTP error codes stay consistent."""
    return rag.validate_ask(question, conversation_id, project_id, doc_ids)


def _prepare_state(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
    agent_mode: Literal["auto", "rag", "agent"] = "auto",
    web_search: bool | None = None,
    *,
    stream: bool = False,
) -> tuple[AgentState, AgentHarness]:
    cleaned = validate_ask(question, conversation_id, project_id, doc_ids)
    if not conversation_id:
        conversation_id = db.create_conversation(cleaned, project_id)["id"]

    search_text, lang = rag.choose_language(cleaned, answer_lang)
    cfg = load_agent_config(web_search_override=web_search)
    state = AgentState(
        question=cleaned,
        search_text=search_text,
        lang=lang,
        conversation_id=conversation_id,
        config=cfg,
        requested_mode=agent_mode,
        project_id=project_id,
        doc_ids=doc_ids,
        top_k=top_k,
        stream=stream,
    )
    harness = AgentHarness(cfg)
    return state, harness


def _persist_turn(state: AgentState) -> list[dict]:
    steps = [s.to_dict() for s in state.trace]
    meta = {"agent_mode": state.agent_mode, "agent_steps": steps}
    db.add_message(state.conversation_id, "user", state.question)
    db.add_message(
        state.conversation_id,
        "assistant",
        state.final_answer,
        state.cited_sources,
        meta=meta,
    )
    return steps


def ask(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
    agent_mode: Literal["auto", "rag", "agent"] = "auto",
    web_search: bool | None = None,
) -> AgentRunResult:
    """Run the Agentic RAG workflow synchronously and persist the turn."""
    state, harness = _prepare_state(
        question,
        conversation_id,
        top_k,
        project_id,
        doc_ids,
        answer_lang,
        agent_mode,
        web_search,
        stream=False,
    )
    graph = build_agent_graph(harness)
    final_state = graph.invoke(state)
    steps = _persist_turn(final_state)
    return AgentRunResult(
        answer=final_state.final_answer,
        sources=final_state.cited_sources,
        conversation_id=final_state.conversation_id,
        agent_mode=final_state.agent_mode,
        agent_steps=steps,
    )


def ask_stream(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
    agent_mode: Literal["auto", "rag", "agent"] = "auto",
    web_search: bool | None = None,
) -> Iterator[dict]:
    """
    Execute the Agentic RAG workflow and yield NDJSON events:
      {"type": "meta",  "conversation_id": ...}
      {"type": "step",  "step": {...}}
      {"type": "token", "text": "..."}
      {"type": "done",  "answer": ..., "sources": [...], "conversation_id": ..., "agent_mode": ..., "agent_steps": [...]}
    """
    state, harness = _prepare_state(
        question,
        conversation_id,
        top_k,
        project_id,
        doc_ids,
        answer_lang,
        agent_mode,
        web_search,
        stream=True,
    )
    yield {"type": "meta", "conversation_id": state.conversation_id}

    graph = build_agent_graph(harness)
    yield from graph.stream(state)

    steps = _persist_turn(state)
    yield {
        "type": "done",
        "answer": state.final_answer,
        "sources": state.cited_sources,
        "conversation_id": state.conversation_id,
        "agent_mode": state.agent_mode,
        "agent_steps": steps,
    }
