"""Agent tool registry, safe executor, and built-in tools."""

from .calculator_tool import CALCULATOR_SPEC, safe_calculate
from .code_tool import CODE_ANALYZER_SPEC, analyze_code
from .executor import SafetyError, SafetyGuard, ToolExecutor
from .rag_tool import RAG_SEARCH_SPEC, search_rag_hits
from .registry import ToolContext, ToolOutcome, ToolRegistry, ToolSpec, build_default_registry
from .search_tool import SEARCH_KNOWLEDGE_SPEC, WebResult, search_websites

__all__ = [
    "CALCULATOR_SPEC",
    "CODE_ANALYZER_SPEC",
    "RAG_SEARCH_SPEC",
    "SEARCH_KNOWLEDGE_SPEC",
    "SafetyError",
    "SafetyGuard",
    "ToolContext",
    "ToolExecutor",
    "ToolOutcome",
    "ToolRegistry",
    "ToolSpec",
    "WebResult",
    "analyze_code",
    "build_default_registry",
    "safe_calculate",
    "search_rag_hits",
    "search_websites",
]
