"""Vector retrieval, score filtering, token budgeting, and source mapping."""

import sys
from dataclasses import dataclass

from ..config import get_settings
from ..vectorstore import SearchHit, search
from .language import estimate_tokens


@dataclass
class Source:
    n: int  # citation number used in the answer: [n]
    doc_id: str
    file_name: str
    page: int
    location: str  # "page 3", "slide 2", "00:01:00–00:02:00", domain, or tool name
    start_sec: float
    score: float
    snippet: str
    source_type: str = "document"  # "document" | "web" | "tool"
    url: str | None = None
    title: str | None = None


def _embed_texts(texts: list[str]) -> list[list[float]]:
    pkg = sys.modules.get(__package__)
    if pkg is not None and hasattr(pkg, "embed_texts"):
        return pkg.embed_texts(texts)
    from ..embeddings import embed_texts

    return embed_texts(texts)


def fit_budget(hits: list[SearchHit], budget: int) -> list[SearchHit]:
    """
    Keep the best chunks until the token budget is used up. On a CPU the
    LLM reads only ~60 tokens/s, so prompt size decides wait time.
    The best chunk is always kept (shortened if it alone exceeds the budget).
    """
    kept: list[SearchHit] = []
    used = 0
    for h in hits:
        cost = estimate_tokens(h.text)
        if used + cost <= budget:
            kept.append(h)
            used += cost
        elif not kept:  # best chunk alone is too long: cut it to fit
            ratio = budget / cost
            kept.append(SearchHit(h.id, h.text[: max(200, int(len(h.text) * ratio))], h.metadata, h.score))
            break
        else:
            break
    return kept


def trim_history(history: list[dict], budget: int) -> list[dict]:
    """Keep the most recent messages that fit the budget; shorten long answers."""
    kept: list[dict] = []
    used = 0
    for m in reversed(history):
        content = m["content"]
        cost = estimate_tokens(content)
        if cost > budget // 2:  # one long answer shouldn't eat the whole budget
            content = content[: int(len(content) * (budget // 2) / cost)] + "…"
            cost = estimate_tokens(content)
        if used + cost > budget:
            break
        kept.append({**m, "content": content})
        used += cost
    kept.reverse()
    # The chat must start with a user turn.
    while kept and kept[0]["role"] != "user":
        kept.pop(0)
    return kept


def retrieve(
    question: str, history: list[dict], top_k: int, doc_ids: list[str] | None = None
) -> list[SearchHit]:
    """
    Find the best chunks. For follow-up questions like "and in 2014?" the
    question alone is too vague, so we ALSO search with the previous user
    question prepended, then keep the best score for each chunk.
    """
    s = get_settings()
    queries = [question]
    previous = [m["content"] for m in history if m["role"] == "user"]
    if previous:
        queries.append(f"{previous[-1]}\n{question}")

    best: dict[str, SearchHit] = {}
    for vector in _embed_texts(queries):
        for hit in search(vector, top_k, doc_ids):
            if hit.id not in best or hit.score > best[hit.id].score:
                best[hit.id] = hit

    hits = sorted(best.values(), key=lambda h: h.score, reverse=True)
    if not hits:
        return []
    # Drop weak chunks: below MIN_SCORE, or far behind the best one.
    floor = max(s.min_score, hits[0].score - s.score_margin)
    return fit_budget([h for h in hits if h.score >= floor][:top_k], s.context_token_budget)


def hits_to_sources(hits: list[SearchHit]) -> list[Source]:
    """Convert retrieved Chroma hits into numbered Source citations."""
    return [
        Source(
            n=i,
            doc_id=str(h.metadata.get("doc_id", "")),
            file_name=str(h.metadata.get("file_name", "?")),
            page=int(h.metadata.get("page", 0)),
            location=str(h.metadata.get("location", f"page {h.metadata.get('page', '?')}")),
            start_sec=float(h.metadata.get("start_sec", -1)),
            score=h.score,
            snippet=h.text[:300],
        )
        for i, h in enumerate(hits, start=1)
    ]
