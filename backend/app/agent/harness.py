"""Agent Harness: coordinates context, tools, execution, safety, loop, and validation."""

from dataclasses import asdict
import sys

from .. import llm as llm_module
from ..rag.prompts import CITATION_RE, finish_answer, is_idk, select_cited
from .config import AgentConfig
from .loop.controller import LoopController
from .loop.stopping import StopController
from .memory.context import ContextManager
from .state import AgentState, VerificationResult
from .tools.executor import SafetyGuard, ToolExecutor
from .tools.registry import ToolContext, ToolRegistry, build_default_registry


def resolve_llm():
    """Return active LLMProvider, honoring test monkeypatches on app.rag.get_llm."""
    rag_pkg = sys.modules.get("app.rag")
    if rag_pkg is not None and hasattr(rag_pkg, "get_llm"):
        return rag_pkg.get_llm()
    return llm_module.get_llm()


class OutputValidator:
    """Validates and sanitizes final answers against gathered evidence."""

    def validate(
        self,
        state: AgentState,
        raw_answer: str,
        context: ContextManager,
    ) -> tuple[str, list[dict], VerificationResult]:
        cleaned = finish_answer(raw_answer, state.lang)

        # Prevent premature "I don't know" in auto mode if ReAct hasn't tried available tools yet.
        if (
            is_idk(cleaned)
            and state.requested_mode == "auto"
            and state.config.enabled
            and not state.needs_react
            and not state.observations
            and state.actionable_tools_available
            and not state.draft_streamed
        ):
            return (
                cleaned,
                [],
                VerificationResult(
                    passed=False,
                    reason="Initial RAG context was insufficient; escalating to ReAct tools.",
                    needs_more_evidence=True,
                ),
            )

        sources = context.sources()
        max_n = len(sources)
        # Strip fabricated citation numbers [k] that don't correspond to any source
        if max_n > 0:
            cleaned = CITATION_RE.sub(
                lambda m: m.group(0) if 1 <= int(m.group(1)) <= max_n else "",
                cleaned,
            ).strip()

        if is_idk(cleaned):
            return (
                cleaned,
                [],
                VerificationResult(
                    passed=True,
                    reason="Honest fallback: no supporting evidence found.",
                    needs_more_evidence=False,
                ),
            )

        if not sources:
            return (
                cleaned,
                [],
                VerificationResult(
                    passed=True,
                    reason="No citable sources available.",
                    needs_more_evidence=False,
                ),
            )

        cited = [asdict(s) for s in select_cited(cleaned, sources)]
        return (
            cleaned,
            cited,
            VerificationResult(
                passed=True,
                reason=f"Verified answer grounded in {len(cited)} source(s).",
                needs_more_evidence=False,
            ),
        )


class AgentHarness:
    """
    Execution environment surrounding the LLM:
      - ContextManager  (conversation & retrieved evidence)
      - ToolRegistry    (explicitly allowed tools)
      - SafetyGuard     (authorization & Pydantic argument validation)
      - ToolExecutor    (timeout & output truncation)
      - StopController  (iteration, timeout, & duplicate guards)
      - LoopController  (continue/tool/answer/stop decisions)
      - OutputValidator (grounding, citation filtering, & cleanup)
    """

    def __init__(
        self,
        config: AgentConfig,
        registry: ToolRegistry | None = None,
        context: ContextManager | None = None,
        stop_controller: StopController | None = None,
        loop_controller: LoopController | None = None,
        validator: OutputValidator | None = None,
    ) -> None:
        self.config = config
        self.registry = registry or build_default_registry()
        self.guard = SafetyGuard(self.registry)
        self.executor = ToolExecutor(self.registry, self.guard)
        self.context = context or ContextManager(config.context_token_budget)
        self.stop_controller = stop_controller or StopController()
        self.loop_controller = loop_controller or LoopController(self.stop_controller)
        self.validator = validator or OutputValidator()

    def get_llm(self):
        return resolve_llm()

    def tool_context(self, state: AgentState) -> ToolContext:
        return ToolContext(
            doc_ids=state.doc_ids,
            top_k=state.top_k or self.config.top_k,
            lang=state.lang,
            allow_web_search=self.config.allow_web_search,
            web_max_results=self.config.web_max_results,
            timeout_s=self.config.tool_timeout_s,
            max_output_chars=self.config.max_tool_output_chars,
        )
