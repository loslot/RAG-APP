"""Answer node: synthesizes grounded responses (sync or streaming) from evidence."""

from collections.abc import Iterator

from ...khmer import strip_foreign_scripts
from ...rag.prompts import IDK, build_messages, is_idk
from ..harness import AgentHarness
from ..prompts import build_agent_answer_messages
from ..state import AgentState, TraceStep

_IDK_PREFIXES = tuple(v.lower().rstrip(".។") for v in IDK.values())


def _might_be_idk_prefix(text: str) -> bool:
    stripped = text.strip().lower()
    if not stripped:
        return True
    return any(p.startswith(stripped) or stripped.startswith(p) for p in _IDK_PREFIXES)


def _no_evidence_fallback(state: AgentState) -> str:
    if not state.observations:
        return IDK[state.lang]
    checked = ", ".join(dict.fromkeys(obs.tool for obs in state.observations))
    if state.lang == "km":
        return f"{IDK['km']} (បានពិនិត្យ៖ {checked} ប៉ុន្តែរកមិនឃើញព័ត៌មានគ្រប់គ្រាន់ទេ។)"
    return f"{IDK['en']} (Checked {checked}, but no supporting evidence was found.)"


def _build_answer_prompt(state: AgentState, harness: AgentHarness) -> tuple[str, list[dict[str, str]]]:
    if state.agent_mode == "rag" and state.initial_hits and not state.observations:
        return build_messages(state.question, state.initial_hits, state.history, state.lang)
    evidence_text = harness.context.format_evidence(state.config.context_token_budget)
    return build_agent_answer_messages(state.question, evidence_text, state.history, state.lang)


def answer_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Synchronously generate `state.draft_answer` from gathered evidence."""
    if not harness.context.has_evidence or state.stop_reason == "no_evidence":
        state.draft_answer = _no_evidence_fallback(state)
    else:
        system, messages = _build_answer_prompt(state, harness)
        state.draft_answer = harness.get_llm().generate(system, messages)

    state.trace.append(
        TraceStep(
            node="answer",
            stage="answering",
            mode=state.agent_mode,
            detail="Drafted grounded answer from gathered evidence."
            if harness.context.has_evidence
            else "No supporting evidence found; returning honest fallback.",
        )
    )
    return state


def stream_answer_tokens(state: AgentState, harness: AgentHarness) -> Iterator[str]:
    """
    Stream answer tokens into `state.draft_answer`.
    Buffers only the tiny opening prefix when in auto fast-RAG mode so a
    premature 'I don't know' can escalate to ReAct before tokens reach the UI.
    """
    if not harness.context.has_evidence or state.stop_reason == "no_evidence":
        fallback = _no_evidence_fallback(state)
        state.draft_answer = fallback
        yield fallback
        state.trace.append(
            TraceStep(
                node="answer",
                stage="answering",
                mode=state.agent_mode,
                detail="No supporting evidence found; returning honest fallback.",
            )
        )
        return

    can_escalate = (
        state.requested_mode == "auto"
        and state.config.enabled
        and not state.needs_react
        and not state.observations
        and state.actionable_tools_available
    )
    system, messages = _build_answer_prompt(state, harness)
    raw_parts: list[str] = []
    held: list[str] = []
    released = not can_escalate

    for piece in harness.get_llm().stream(system, messages):
        raw_parts.append(piece)
        out = strip_foreign_scripts(piece) if state.lang == "km" else piece
        if not released:
            held.append(out)
            joined = "".join(raw_parts)
            if len(joined) > 160 or (not _might_be_idk_prefix(joined) and not is_idk(joined)):
                released = True
                state.draft_streamed = True
                flushed = "".join(held)
                held.clear()
                if flushed:
                    yield flushed
        elif out:
            state.draft_streamed = True
            yield out

    state.draft_answer = "".join(raw_parts)
    if not released and held:
        # Only flush held IDK tokens if we won't escalate to ReAct.
        if not (can_escalate and is_idk(state.draft_answer)):
            flushed = "".join(held)
            if flushed:
                state.draft_streamed = True
                yield flushed

    state.trace.append(
        TraceStep(
            node="answer",
            stage="answering",
            mode=state.agent_mode,
            detail="Drafted grounded answer from gathered evidence.",
        )
    )
