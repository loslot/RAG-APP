"""Agent configuration derived from application Settings."""

from dataclasses import dataclass

from ..config import get_settings


@dataclass(frozen=True)
class AgentConfig:
    enabled: bool = True
    max_iterations: int = 6
    tool_timeout_s: float = 15.0
    total_timeout_s: float = 200.0
    max_tool_output_chars: int = 4000
    max_repeated_calls: int = 2
    allow_web_search: bool = True
    web_max_results: int = 4
    context_token_budget: int = 1500
    history_turns: int = 3
    history_token_budget: int = 500
    top_k: int = 5


def load_agent_config(web_search_override: bool | None = None) -> AgentConfig:
    """Build an immutable AgentConfig from current Settings and per-request flags."""
    s = get_settings()
    allow_web = s.agent_web_search if web_search_override is None else web_search_override
    return AgentConfig(
        enabled=s.agent_enabled,
        max_iterations=s.agent_max_iterations,
        tool_timeout_s=s.agent_tool_timeout_s,
        total_timeout_s=s.agent_total_timeout_s,
        max_tool_output_chars=s.agent_max_tool_output,
        allow_web_search=allow_web,
        web_max_results=s.agent_web_max_results,
        context_token_budget=s.context_token_budget,
        history_turns=s.history_turns,
        history_token_budget=s.history_token_budget,
        top_k=s.top_k,
    )
