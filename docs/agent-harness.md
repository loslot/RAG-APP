# Agent Harness

The **Agent Harness** (`backend/app/agent/harness.py`) is the controlled execution environment surrounding the LLM. Instead of allowing the model to execute arbitrary commands or hallucinate answers, every step flows through bounded, validated components.

## Harness Components

| Component | Module | Responsibility |
|---|---|---|
| **Context manager** | `agent/memory/context.py` (`ContextManager`) | Deduplicates retrieved chunks, web results, and tool outputs; assigns sequential `[1]`, `[2]` citation IDs; enforces `context_token_budget` when formatting evidence. |
| **Conversation memory** | `agent/memory/conversation.py` (`load_conversation_history`) | Loads the most recent `HISTORY_TURNS` messages from SQLite trimmed to `HISTORY_TOKEN_BUDGET`. |
| **Tool registry** | `agent/tools/registry.py` (`ToolRegistry`) | Explicit allow-list of registered tools (`rag_search`, `search_knowledge`, `calculator`, `code_analyzer`) with Pydantic argument schemas. |
| **Safety guard** | `agent/tools/executor.py` (`SafetyGuard`) | Rejects unregistered tools, enforces `allow_web_search`, validates arguments against each tool's Pydantic model, and blocks malformed payloads. |
| **Tool executor** | `agent/tools/executor.py` (`ToolExecutor`) | Executes authorized handlers in a bounded worker thread with `tool_timeout_s` and truncates outputs exceeding `max_tool_output_chars`. |
| **State manager** | `agent/state.py` (`AgentState`) | Tracks conversation history, initial hits, tool observations, iteration counter, `seen_calls`, trace steps, mode (`rag`/`agent`/`web`), and verification state. |
| **Loop controller** | `agent/loop/controller.py` (`LoopController`) | Routes ReAct decisions (`tool`, `answer`, `idk`), detects actionable tools, and prevents premature `"I don't know"` responses when recovery tools remain. |
| **Stop controller** | `agent/loop/stopping.py` (`StopController`) | Enforces `max_iterations`, `total_timeout_s`, and `max_repeated_calls` duplicate detection. |
| **Output validator** | `agent/harness.py` (`OutputValidator`) & `agent/nodes/verify.py` | Runs `finish_answer` cleanup, strips out-of-range `[k]` citations, escalates premature `IDK` in `auto` mode, and filters `cited_sources` with `select_cited`. |

## Preventing Premature "I Don't Know" Without Hallucination

1. **Before LLM generation**: If initial RAG retrieval returns 0 hits in `auto` mode and actionable tools exist (`rag_search(broaden=True)` on indexed docs, `search_knowledge` when enabled, or `calculator`/`code_analyzer`), the workflow enters ReAct rather than immediately returning `IDK`.
2. **During streaming/fast-RAG**: `stream_answer_tokens` buffers only the brief opening prefix while it matches an `IDK` prefix; if the model emits a premature `IDK`, `verify_node` escalates to ReAct before any `IDK` text is streamed to the user.
3. **Inside ReAct**: If the model prematurely emits `{"action": "idk"}` (or malformed non-JSON) before trying recovery tools, `LoopController` runs one recovery check (`suggest_fallback_tool`) to try broadened RAG or approved web search.
4. **Honest fallback**: If all retrieval and available tools return no supporting evidence, `OutputValidator` returns an honest `"I don't know"` response with `sources = []`—never inventing facts or citations.
