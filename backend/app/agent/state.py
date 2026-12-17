"""Shared state, tool call/result, and trace structures for the Agent graph."""

from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Literal

from ..rag.retrieval import Source
from ..vectorstore import SearchHit
from .config import AgentConfig


@dataclass
class ToolCall:
    id: str
    tool: str
    arguments: dict[str, Any] = field(default_factory=dict)
    thought: str = ""


@dataclass
class ToolResult:
    call_id: str
    tool: str
    arguments: dict[str, Any]
    ok: bool
    output: str
    error: str | None = None
    sources: list[Source] = field(default_factory=list)
    hits: list[SearchHit] = field(default_factory=list)
    evidence_texts: list[str] = field(default_factory=list)
    urls: list[dict[str, str]] = field(default_factory=list)
    truncated: bool = False
    duration_ms: int = 0


@dataclass
class TraceStep:
    node: str
    stage: str
    mode: Literal["rag", "agent", "web"]
    detail: str
    tool: str | None = None
    query: str | None = None
    urls: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node": self.node,
            "stage": self.stage,
            "mode": self.mode,
            "detail": self.detail,
            "tool": self.tool,
            "query": self.query,
            "urls": self.urls,
        }


@dataclass
class AgentDecision:
    thought: str
    action: Literal["tool", "answer", "idk"]
    tool: str | None = None
    arguments: dict[str, Any] = field(default_factory=dict)
    answer: str | None = None


@dataclass
class VerificationResult:
    passed: bool
    reason: str
    needs_more_evidence: bool = False
    revised_answer: str | None = None


@dataclass
class AgentState:
    question: str
    search_text: str
    lang: str
    conversation_id: str
    config: AgentConfig
    requested_mode: Literal["auto", "rag", "agent"] = "auto"
    project_id: str | None = None
    doc_ids: list[str] | None = None
    top_k: int | None = None
    stream: bool = False

    # Memory & retrieved context
    history: list[dict] = field(default_factory=list)
    initial_hits: list[SearchHit] = field(default_factory=list)
    observations: list[ToolResult] = field(default_factory=list)

    # Plan & loop state
    started_at: float = field(default_factory=monotonic)
    iteration: int = 0
    seen_calls: dict[str, int] = field(default_factory=dict)
    stop_reason: str | None = None
    needs_react: bool = False
    decision: AgentDecision | None = None
    pending_call: ToolCall | None = None
    actionable_tools_available: bool = False
    retried_from_idk: bool = False

    # Synthesis & verification
    draft_answer: str = ""
    draft_streamed: bool = False
    final_answer: str = ""
    cited_sources: list[dict] = field(default_factory=list)
    agent_mode: Literal["rag", "agent", "web"] = "rag"
    trace: list[TraceStep] = field(default_factory=list)
    verification: VerificationResult | None = None

    def elapsed_s(self) -> float:
        return monotonic() - self.started_at
