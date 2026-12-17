# ReAct Loop Engineering

The ReAct (**Reason -> Act -> Observe**) workflow is orchestrated by `backend/app/agent/graph.py` using a LangGraph-style `StateGraph` (`planner -> retrieve -> reason -> tool_call -> observe -> answer -> verify`).

## Workflow Graph

```mermaid
flowchart TD
    START([START]) --> PLAN[planner<br/>load history · detect tools]
    PLAN --> RET[retrieve<br/>initial ChromaDB search]
    RET -->|needs_react| REASON[reason<br/>LLM chooses tool / answer / idk]
    RET -->|fast RAG| ANS[answer<br/>synthesize + cite]
    REASON -->|pending tool call| TOOL[tool_call<br/>SafetyGuard + ToolExecutor]
    TOOL --> OBS[observe<br/>ContextManager + iteration++]
    OBS --> REASON
    REASON -->|answer / idk / stop| ANS
    ANS --> VER[verify<br/>OutputValidator + select_cited]
    VER -->|premature IDK & tools remain| REASON
    VER -->|verified| DONE([END])
```

## Safeguards and Controls

Configured via `backend/app/config.py` and `backend/app/agent/config.py`:

- **Iteration cap** (`AGENT_MAX_ITERATIONS=6`, allowed `1..8`): `StopController.check_budget` stops the ReAct loop once `state.iteration >= max_iterations` and routes cleanly to `answer` (if evidence exists) or honest `IDK`.
- **Total timeout** (`AGENT_TOTAL_TIMEOUT_S=200`): stops long multi-step loops before exhausting client/server timeouts.
- **Tool timeout & output cap** (`AGENT_TOOL_TIMEOUT_S=15`, `AGENT_MAX_TOOL_OUTPUT=4000`): enforced per tool call inside `ToolExecutor`.
- **Duplicate call prevention**: `canonical_call_key` normalizes tool name + arguments to detect identical repeated tool calls (`max_repeated_calls=2`). Repeating a call blocks duplicate execution and either tries an untried recovery tool (`suggest_fallback_tool`) or stops the loop.
- **Evidence requirement**: `LoopController` prevents transitioning to `"answer"` if `ContextManager.has_evidence` is `False` (unless recovery tools have already been exhausted).
- **Empty search protection**: Retrieval tools (`rag_search`, `search_knowledge`) only add citable sources when they return real hits/results; `"No matching passages"` messages stay in planner notes rather than becoming fake sources.
