# AGENTS.md — Contributor & AI Coding Guide for LosRAG

This document summarizes LosRAG's architecture, invariants, and verification commands for contributors and coding agents.

## Architecture Summary

- **Backend (`backend/app/`)**: FastAPI + Python 3.12.
  - **Existing RAG stack**: `config.py`, `llm.py` (Ollama / Claude), `embeddings.py` (`bge-m3`), `vectorstore.py` (ChromaDB), `chunker.py`, `ingest.py`, `loaders/`, `db/` (SQLite), `rag/` (language detection, retrieval, prompts, citations).
  - **Agent system (`backend/app/agent/`)**:
    - `harness.py`: `AgentHarness` + `OutputValidator`
    - `graph.py`: LangGraph-style `StateGraph` (`planner -> retrieve -> reason <-> tool_call -> observe -> answer -> verify`)
    - `runtime.py`: `ask()`, `ask_stream()`, `validate_ask()`, SQLite turn persistence
    - `loop/`: `react.py`, `controller.py`, `stopping.py`
    - `tools/`: `registry.py`, `executor.py`, `rag_tool.py`, `search_tool.py`, `calculator_tool.py`, `code_tool.py`
    - `nodes/`: `planner.py`, `retrieve.py`, `tool_call.py`, `observe.py`, `answer.py`, `verify.py`
    - `memory/`: `context.py`, `conversation.py`
  - **API (`backend/app/routers/chat.py`)**: `/ask` and `/ask/stream` route through `app.agent`.
- **Frontend (`frontend/`)**: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, `highlight.js`.
  - `lib/api.ts`, `lib/prefs.ts`, `lib/chat-store.tsx` handle `agent_mode`, `web_search`, and streaming `step` / `token` / `done` NDJSON events.
  - `components/Chat.tsx`, `components/AgentSteps.tsx`, `components/SourceList.tsx` render mode toggles, ReAct trace steps, and `document` / `web` / `tool` citations.
  - `lib/locales/en.ts` and `lib/locales/km.ts` must stay key-synchronized (`Dict` type).

## Key Engineering Invariants

1. **No duplicated RAG storage**: `agent/tools/rag_tool.py` and `agent/nodes/retrieve.py` MUST delegate to `app.rag` / `app.vectorstore`, never create separate Chroma clients or embedding calls.
2. **Testability hooks**: `app/agent/harness.py` and `app/agent/tools/rag_tool.py` resolve `rag.get_llm` and `rag.embed_texts` via the `app.rag` module so `tests/conftest.py` monkeypatching works cleanly without Ollama.
3. **Safety guards**: Never add `eval`, `exec`, or shell execution tools. External URL fetching must pass `is_safe_public_url` (including across HTTP redirects).
4. **Honesty & Khmer support**: Preserve `IDK["en"]` / `IDK["km"]`, `KHMER_STYLE`, and `clean_khmer_answer`. Do not invent facts or out-of-range `[n]` citations.
5. **Runtime performance note**: Default local setup targets CPU execution (4B models like `qwen3:4b-instruct-2507-q4_K_M` or `gemma3:4b`, `OLLAMA_KEEP_ALIVE=60m`, `CONTEXT_TOKEN_BUDGET=1500`). `auto` mode fast-paths strong RAG matches in 1 LLM call and only enters the ReAct loop when needed.

## Verification Commands

Backend (runs offline without Ollama):
```bash
cd backend
.venv/bin/python -m pytest -v
```

Frontend:
```bash
cd frontend
npx tsc --noEmit
npm run lint
npm run build
```
