# LosRAG Architecture (Agentic RAG)

LosRAG keeps its existing ingestion, embeddings, vectorstore, LLM provider, and core RAG modules intact and wraps them with an **Agentic RAG** execution layer (`backend/app/agent/`) and live trace UI (`frontend/`).

## System Overview

```mermaid
flowchart LR
    U([Browser User]) <-->|HTTP + NDJSON Stream| FE[Next.js Frontend<br/>Chat · Agent Mode · Steps · Sources]
    FE <-->|REST API| API[FastAPI Backend<br/>routers/chat.py · status.py]
    API --> ING[Ingestion Pipeline<br/>ingest.py · loaders/ · chunker.py]
    API --> RT[Agent Runtime<br/>agent/runtime.py]
    RT --> HAR[Agent Harness<br/>agent/harness.py]
    HAR --> GRAPH[StateGraph Workflow<br/>agent/graph.py]
    GRAPH --> NODES[Nodes: planner · retrieve · reason<br/>tool_call · observe · answer · verify]
    NODES --> RAG[Existing RAG Stack<br/>app/rag/ · embeddings.py · vectorstore.py]
    NODES --> TOOLS[Tool Executor & Registry<br/>rag_search · search_knowledge · calculator · code_analyzer]
    NODES --> LLM[LLM Providers<br/>app/llm.py: Ollama or Claude]
    ING --> FS[(data/uploads)]
    ING --> VDB[(ChromaDB<br/>data/chroma)]
    RAG --> VDB
    API <--> SQL[(SQLite<br/>data/app.db)]
```

## Core Principle: Reuse Without Duplication

- **Embeddings & Vector Store** (`backend/app/embeddings.py`, `backend/app/vectorstore.py`): single source of truth for `bge-m3` embeddings and ChromaDB cosine similarity search.
- **RAG Retrieval & Prompts** (`backend/app/rag/`): handles language detection (`choose_language`), token estimation, strict cosine retrieval (`retrieve`), prompt hints (`CODE_HINT`, `KHMER_STYLE`), post-generation cleanup (`finish_answer`), and citation filtering (`select_cited`).
- **Agent Layer** (`backend/app/agent/`): calls the existing RAG retrieval stack via `agent/tools/rag_tool.py` and `agent/nodes/retrieve.py` instead of duplicating embeddings or Chroma logic.

## Execution Modes

`POST /ask` and `POST /ask/stream` accept `agent_mode` (`"auto" | "rag" | "agent"`) and `web_search` (`bool | null`):

| Requested Mode | Behavior |
|---|---|
| `auto` (default) | Runs initial RAG retrieval first. Fast RAG streams directly when high-confidence passages answer the question. If initial retrieval yields nothing (or fast RAG returns a premature `"I don't know"` when actionable tools exist, or math/code is detected), seamlessly escalates into the ReAct loop. |
| `rag` | Direct RAG only; never invokes the ReAct loop or external/utility tools. |
| `agent` | Always runs the ReAct loop (`reason -> tool_call -> observe`) before final answer synthesis and verification. |

## Persistence & Streaming

- **Streaming NDJSON events** (`/ask/stream`):
  - `meta`: `{"type": "meta", "conversation_id": "..."}`
  - `step`: `{"type": "step", "step": {"node", "stage", "mode", "detail", "tool", "query", "urls"}}`
  - `token`: `{"type": "token", "text": "..."}`
  - `done`: `{"type": "done", "answer": "...", "sources": [...], "conversation_id": "...", "agent_mode": "rag|agent|web", "agent_steps": [...]}`
- **SQLite Storage** (`backend/app/db/`): `messages.meta_json` stores `agent_mode` and `agent_steps`, so reopened chats retain their mode badge and step trace.

See also:
- [Agent Harness](agent-harness.md)
- [Tool Calling](tool-calling.md)
- [ReAct Loop](react-loop.md)
