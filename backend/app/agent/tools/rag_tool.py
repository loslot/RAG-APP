"""RAG search tool wrapping the existing embeddings + Chroma vectorstore pipeline."""

from pydantic import BaseModel, Field

from ... import rag
from ...config import get_settings
from ...vectorstore import SearchHit, count_chunks, search
from .registry import ToolContext, ToolOutcome, ToolSpec


class RagSearchArgs(BaseModel):
    query: str = Field(
        min_length=1,
        max_length=1000,
        description="Focused search query for uploaded documents (English or Khmer).",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum chunks to retrieve.",
    )
    broaden: bool = Field(
        default=False,
        description="Set true if strict search returned nothing and you need lower-score fallback matches.",
    )


def search_rag_hits(
    query: str,
    history: list[dict],
    top_k: int,
    doc_ids: list[str] | None = None,
    *,
    broaden: bool = False,
) -> list[SearchHit]:
    """
    Search ChromaDB via the existing RAG retrieval stack (no duplicated embed/vector code).
    When `broaden=True`, relaxes MIN_SCORE / SCORE_MARGIN slightly for fallback queries.
    """
    if not broaden:
        return rag.retrieve(query, history, top_k, doc_ids)

    s = get_settings()
    vector = rag.embed_texts([query])[0]
    hits = sorted(search(vector, top_k, doc_ids), key=lambda h: h.score, reverse=True)
    if not hits:
        return []
    floor = min(s.min_score, 0.15)
    filtered = [h for h in hits if h.score >= floor][:top_k]
    return rag.fit_budget(filtered, s.context_token_budget)


def _handle_rag_search(args: RagSearchArgs, ctx: ToolContext) -> ToolOutcome:
    has_chunks = any(count_chunks(d) for d in ctx.doc_ids) if ctx.doc_ids else count_chunks() > 0
    if not has_chunks:
        return ToolOutcome(output="No indexed documents available to search.")

    hits = search_rag_hits(
        args.query,
        history=[],
        top_k=args.top_k,
        doc_ids=ctx.doc_ids,
        broaden=args.broaden,
    )
    if not hits:
        return ToolOutcome(
            output=f"No matching passages found in uploaded documents for '{args.query}'."
        )

    sources = rag.hits_to_sources(hits)
    lines = [
        f"- [{s.file_name}, {s.location}, score={s.score:.2f}]: {h.text[:400]}"
        for h, s in zip(hits, sources)
    ]
    return ToolOutcome(
        output=f"Found {len(hits)} document passage(s):\n" + "\n".join(lines),
        sources=sources,
        hits=hits,
        evidence_texts=[h.text for h in hits],
    )


RAG_SEARCH_SPEC = ToolSpec(
    name="rag_search",
    description=(
        "Search the user's uploaded documents (ChromaDB) via embeddings. "
        "Use specific keywords or set broaden=true if strict search returned nothing."
    ),
    args_schema=RagSearchArgs,
    handler=_handle_rag_search,
)
