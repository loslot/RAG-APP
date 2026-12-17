"""Context manager maintaining retrieved passages, tool outputs, and numbered sources."""

from dataclasses import dataclass

from ...rag.language import estimate_tokens
from ...rag.retrieval import Source, hits_to_sources
from ...vectorstore import SearchHit
from ..state import ToolResult


@dataclass
class EvidenceEntry:
    source: Source
    text: str


class ContextManager:
    """Tracks deduplicated evidence entries and formats bounded context for prompts."""

    def __init__(self, token_budget: int) -> None:
        self.token_budget = token_budget
        self._entries: list[EvidenceEntry] = []
        self._seen_keys: set[tuple[str, str, str]] = set()
        self._tool_notes: list[str] = []

    @property
    def has_evidence(self) -> bool:
        return bool(self._entries)

    @property
    def has_sources(self) -> bool:
        return bool(self._entries)

    def add_note(self, note: str) -> None:
        """Record a harness or verification observation for the ReAct planner."""
        if note.strip():
            self._tool_notes.append(note.strip())

    def sources(self) -> list[Source]:
        return [e.source for e in self._entries]

    def _dedupe_key(self, s: Source, extra: str = "") -> tuple[str, str, str, str]:
        return (s.source_type, s.url or s.doc_id or s.file_name, s.location, extra)

    def add_hits(self, hits: list[SearchHit]) -> list[Source]:
        """Add vector search hits, assigning sequential citation numbers."""
        added: list[Source] = []
        for hit, src in zip(hits, hits_to_sources(hits)):
            key = self._dedupe_key(src, hit.id or hit.text[:80])
            if key in self._seen_keys:
                continue
            self._seen_keys.add(key)
            numbered = Source(
                n=len(self._entries) + 1,
                doc_id=src.doc_id,
                file_name=src.file_name,
                page=src.page,
                location=src.location,
                start_sec=src.start_sec,
                score=src.score,
                snippet=src.snippet,
                source_type="document",
            )
            self._entries.append(EvidenceEntry(source=numbered, text=hit.text))
            added.append(numbered)
        return added

    def add_sources(self, sources: list[Source], texts: list[str]) -> list[Source]:
        """Add external/tool sources with full evidence text."""
        added: list[Source] = []
        for src, text in zip(sources, texts):
            extra = text[:80] if src.source_type == "tool" else ""
            key = self._dedupe_key(src, extra)
            if key in self._seen_keys:
                continue
            self._seen_keys.add(key)
            numbered = Source(
                n=len(self._entries) + 1,
                doc_id=src.doc_id,
                file_name=src.file_name,
                page=src.page,
                location=src.location,
                start_sec=src.start_sec,
                score=src.score,
                snippet=src.snippet,
                source_type=src.source_type,
                url=src.url,
                title=src.title,
            )
            self._entries.append(EvidenceEntry(source=numbered, text=text))
            added.append(numbered)
        return added

    def add_observation(self, result: ToolResult) -> None:
        """Record a tool execution's structured sources and concise trace text."""
        if result.hits:
            self.add_hits(result.hits)
        elif result.sources:
            texts = result.evidence_texts or [s.snippet for s in result.sources]
            self.add_sources(result.sources, texts)
        if result.ok and result.output:
            if not result.hits and not result.sources and result.tool not in ("rag_search", "search_knowledge"):
                # Standalone analysis/calculation tools produce direct evidence (e.g., calculator, code_analyzer).
                tool_src = Source(
                    n=len(self._entries) + 1,
                    doc_id="",
                    file_name=result.tool,
                    page=0,
                    location=f"tool:{result.tool}",
                    start_sec=-1.0,
                    score=1.0,
                    snippet=result.output[:300],
                    source_type="tool",
                    title=result.tool,
                )
                key = self._dedupe_key(tool_src, result.output[:120])
                if key not in self._seen_keys:
                    self._seen_keys.add(key)
                    self._entries.append(EvidenceEntry(source=tool_src, text=result.output))
            self._tool_notes.append(f"[{result.tool}] ok: {result.output[:350]}")
        elif not result.ok:
            self._tool_notes.append(f"[{result.tool}] error: {result.error or 'failed'}")

    def format_observations_for_react(self) -> str:
        """Summarize tool history + gathered evidence for the ReAct planner."""
        lines: list[str] = []
        if self._tool_notes:
            lines.append("TOOL HISTORY:")
            lines.extend(f"- {note}" for note in self._tool_notes[-6:])
        if self._entries:
            lines.append("\nGATHERED EVIDENCE:")
            lines.append(self.format_evidence(self.token_budget))
        return "\n".join(lines).strip()

    def format_evidence(self, budget: int | None = None) -> str:
        """Format numbered evidence items within the token budget."""
        limit = budget or self.token_budget
        blocks: list[str] = []
        used = 0
        for entry in self._entries:
            s = entry.source
            if s.source_type == "web" and s.url:
                header = f"[{s.n}] (web: {s.title or s.file_name}, {s.url})"
            elif s.source_type == "tool":
                header = f"[{s.n}] (tool: {s.file_name})"
            else:
                header = f"[{s.n}] (document: {s.file_name}, {s.location})"
            block = f"{header}\n{entry.text}"
            cost = estimate_tokens(block)
            if used + cost <= limit:
                blocks.append(block)
                used += cost
            elif not blocks:
                ratio = max(0.1, limit / max(1, cost))
                blocks.append(f"{header}\n{entry.text[: max(200, int(len(entry.text) * ratio))]}")
                break
            else:
                break
        return "\n\n".join(blocks)
