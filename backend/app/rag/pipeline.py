"""RAG pipeline orchestration for synchronous and streaming answers."""

import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass

from .. import db
from ..config import get_settings
from ..khmer import strip_foreign_scripts
from ..vectorstore import SearchHit
from .language import choose_language
from .prompts import IDK, build_messages, finish_answer, select_cited
from .retrieval import hits_to_sources, retrieve, trim_history


@dataclass
class AskResult:
    answer: str
    sources: list[dict]
    conversation_id: str | None


def _get_llm():
    pkg = sys.modules.get(__package__)
    if pkg is not None and hasattr(pkg, "get_llm"):
        return pkg.get_llm()
    from ..llm import get_llm

    return get_llm()


def validate_ask(
    question: str,
    conversation_id: str | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
) -> str:
    """Validate ask inputs and existence of referenced conversation/project."""
    cleaned = question.strip()
    if not cleaned:
        raise ValueError("Question is empty.")
    if doc_ids is not None and not doc_ids:
        raise ValueError("Select at least one source, or search all sources.")
    if conversation_id:
        if db.get_conversation(conversation_id) is None:
            raise LookupError(f"Conversation '{conversation_id}' not found.")
    elif project_id and db.get_project(project_id) is None:
        raise LookupError(f"Project '{project_id}' not found.")
    return cleaned


def _prepare(
    question: str,
    conversation_id: str | None,
    top_k: int | None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
) -> tuple[str, str, list[dict], str, list[SearchHit]]:
    """Shared first half of ask() and ask_stream()."""
    s = get_settings()
    question = validate_ask(question, conversation_id, project_id, doc_ids)
    if not conversation_id:
        conversation_id = db.create_conversation(question, project_id)["id"]

    history = db.get_messages(conversation_id, limit=s.history_turns * 2) if s.history_turns else []
    history = trim_history(history, s.history_token_budget)
    search_text, lang = choose_language(question, answer_lang)
    hits = retrieve(search_text, history, top_k or s.top_k, doc_ids)
    return question, conversation_id, history, lang, hits


def ask(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
) -> AskResult:
    """Run retrieve -> augment -> generate synchronously and persist the turn."""
    question, conv_id, history, lang, hits = _prepare(
        question, conversation_id, top_k, project_id, doc_ids, answer_lang
    )

    if not hits:  # nothing relevant -> don't waste an LLM call
        answer, sources = IDK[lang], []
    else:
        system, messages = build_messages(question, hits, history, lang)
        answer = finish_answer(_get_llm().generate(system, messages), lang)
        sources = [asdict(x) for x in select_cited(answer, hits_to_sources(hits))]

    db.add_message(conv_id, "user", question)
    db.add_message(conv_id, "assistant", answer, sources)
    return AskResult(answer=answer, sources=sources, conversation_id=conv_id)


def ask_stream(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
) -> Iterator[dict]:
    """
    Same as ask(), but yields NDJSON events while the answer is being written:
      {"type": "meta",  "conversation_id": ...}
      {"type": "token", "text": "..."}           (zero or more times)
      {"type": "done",  "answer": ..., "sources": [...], "conversation_id": ...}
      {"type": "error", "message": ...}          (handled by the router)
    """
    question, conv_id, history, lang, hits = _prepare(
        question, conversation_id, top_k, project_id, doc_ids, answer_lang
    )
    yield {"type": "meta", "conversation_id": conv_id}

    if not hits:
        answer, sources = IDK[lang], []
        yield {"type": "token", "text": answer}
    else:
        system, messages = build_messages(question, hits, history, lang)
        parts: list[str] = []
        for text in _get_llm().stream(system, messages):
            parts.append(text)
            # Live text: drop foreign-script junk now; full cleanup runs at the end.
            if lang == "km":
                text = strip_foreign_scripts(text)
            if text:
                yield {"type": "token", "text": text}
        answer = finish_answer("".join(parts), lang)
        sources = [asdict(x) for x in select_cited(answer, hits_to_sources(hits))]

    db.add_message(conv_id, "user", question)
    db.add_message(conv_id, "assistant", answer, sources)
    yield {
        "type": "done",
        "answer": answer,
        "sources": sources,
        "conversation_id": conv_id,
    }
