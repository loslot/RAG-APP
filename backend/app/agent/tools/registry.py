"""Tool definitions and registry for validated LLM function calling."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from ...rag.retrieval import Source
from ...vectorstore import SearchHit


@dataclass(frozen=True)
class ToolContext:
    doc_ids: list[str] | None = None
    top_k: int = 5
    lang: str = "en"
    allow_web_search: bool = False
    web_max_results: int = 4
    timeout_s: float = 15.0
    max_output_chars: int = 4000


@dataclass
class ToolOutcome:
    output: str
    sources: list[Source] = field(default_factory=list)
    hits: list[SearchHit] = field(default_factory=list)
    evidence_texts: list[str] = field(default_factory=list)
    urls: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_schema: type[BaseModel]
    handler: Callable[[BaseModel, ToolContext], ToolOutcome]
    requires_web: bool = False


class ToolRegistry:
    """Central registry of explicitly allowed, schema-validated agent tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def available_tools(self, allow_web: bool = False) -> list[ToolSpec]:
        return [
            t for t in self._tools.values() if not t.requires_web or allow_web
        ]

    def is_available(self, name: str, allow_web: bool = False) -> bool:
        spec = self._tools.get(name)
        return spec is not None and (not spec.requires_web or allow_web)

    def describe_for_prompt(self, allow_web: bool = False) -> str:
        """Render tool names, descriptions, and argument JSON schemas for the LLM."""
        lines: list[str] = []
        for spec in self.available_tools(allow_web=allow_web):
            schema = spec.args_schema.model_json_schema()
            props: dict[str, Any] = {}
            for k, v in schema.get("properties", {}).items():
                props[k] = {
                    key: v[key]
                    for key in ("type", "description", "default", "minimum", "maximum")
                    if key in v
                }
            required = schema.get("required", [])
            lines.append(
                f"- {spec.name}: {spec.description}\n"
                f"  arguments (required={required}): {json.dumps(props)}"
            )
        return "\n".join(lines)


def build_default_registry() -> ToolRegistry:
    """Create a registry containing the four built-in safe RAG/utility tools."""
    from .calculator_tool import CALCULATOR_SPEC
    from .code_tool import CODE_ANALYZER_SPEC
    from .rag_tool import RAG_SEARCH_SPEC
    from .search_tool import SEARCH_KNOWLEDGE_SPEC

    reg = ToolRegistry()
    reg.register(RAG_SEARCH_SPEC)
    reg.register(SEARCH_KNOWLEDGE_SPEC)
    reg.register(CALCULATOR_SPEC)
    reg.register(CODE_ANALYZER_SPEC)
    return reg
