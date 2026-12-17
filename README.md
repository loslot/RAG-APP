# LosRAG

**Chat with your own documents, in Khmer (ខ្មែរ) or English.**
Private, local, and honest: every answer shows where it came from.

</div>

---

## What is LosRAG?

LosRAG is a personal AI assistant that answers questions **from your own files**:
PDFs, Word, PowerPoint, Excel, images, audio, video and source code. You upload
documents, ask a question in Khmer or English, and LosRAG replies in the same
language, citing the exact file and page, slide, sheet or timestamp it used.

It is built on **Agentic RAG (Retrieval-Augmented Generation + ReAct Agent Harness)**:
instead of letting an AI model answer from memory—or prematurely giving up with
*"I don't know"* on a strict first retrieval—LosRAG wraps its existing RAG stack in an
**Agent Harness**, **Tool Calling** registry, and **ReAct (Reason → Act → Observe)**
workflow. When your documents don't match on the first query, the agent can reformulate
or broaden document search, run safe utility tools (`calculator`, `code_analyzer`), or
optionally fall back to approved public web search (`search_knowledge`), then verify the
evidence before answering. If all tools and retrieval still find nothing, it honestly
says so without inventing facts.

### Why I built it
- **Khmer is under-served.** Most AI tools work well in English but struggle with
  Khmer text, which has no spaces between words and stacked characters. LosRAG is
  designed for Khmer from the ground up.
- **Privacy.** By default everything runs **on your own computer** with
  [Ollama](https://ollama.com): your documents never leave your machine.
- **Trust.** Every answer has numbered citations `[1] [2]` you can click to open the
  original file at the right page or video second.

The logo is the **Romdoul flower (ផ្ការំដួល)**, Cambodia's national flower, and its
soft gold is the app's main colour.

---

## Features

**Ask your documents (Agentic RAG)**
- Chat in **Khmer or English**; answers come back in the language you asked in,
  even when the document is in the other language. Write *"answer in Khmer"* in any
  question, or set a fixed **Answer language** in Settings.
- **Mode switch (`Auto` / `RAG` / `Agent`)**: `Auto` tries fast RAG first and
  seamlessly escalates to the ReAct agent when initial passages are missing or insufficient;
  `RAG` stays purely document-only; `Agent` always runs the ReAct loop.
- **Tool Calling & Web Fallback**: safely invokes explicitly registered tools—`rag_search`
  (strict & broadened ChromaDB search), `calculator` (AST math), `code_analyzer` (static
  inspection), and optional `search_knowledge` (toggleable **Web** pill in the chat bar).
- **Live Agent Steps trace**: watch the agent plan, retrieve, call tools, observe, and
  verify citations in real time, then expand past steps on any saved message.
- **Choose your sources**: search all documents, or tick only the files you want in the
  picker next to the send button.
- **Live answers**: text appears word by word, like ChatGPT or Claude.
- **Citations**: `[1]` badges plus a source list covering uploaded documents (`page` /
  `slide` / `sheet` / timestamp), clickable web sources, and tool outputs.
- **Honest answers, no premature failure**: prevents premature *"I don't know"* when a
  better query, broadened threshold, or tool can answer—while still refusing to invent
  facts when all retrieval and tools fail.
- **Follow-up questions** understand the previous turns ("and in 2014?").
- **Code answers**: code from your files comes back in code blocks with **editor-style
  syntax colours** (Python, JavaScript, Java, C/C++, SQL, …) and a Copy button.

**Many file types**
| Type | Extensions | How it is read |
|---|---|---|
| PDF | `.pdf` | Text extraction; scanned pages go through OCR |
| Office | `.docx` `.pptx` `.xlsx` `.csv` | Paragraphs and tables, slides and speaker notes, rows as `Header: value` |
| Text and code | `.txt` `.md` `.py` `.js` `.ts` `.java` `.c` `.cpp` `.go` `.rs` `.sql` `.html` `.css` `.json` `.yaml` … | As-is, indentation kept |
| Images | `.png` `.jpg` `.webp` `.tif` … | OCR (Tesseract, Khmer and English) |
| Audio and video | `.mp3` `.wav` `.m4a` `.mp4` `.mkv` `.mov` `.webm` … | Speech-to-text (Whisper) with timestamps |

**Organise your work**
- **Projects**: group related chats like folders and start a new chat inside a project.
- **Search** (`Ctrl+K`): find any chat by its title or by words in its questions and answers.
- **Chat menu ⋯**: rename, pin to the top, add to a project, delete.
- **Copy** button under every answer.

**Make it yours (Settings)**
- **General**: theme (System / Light / Dark), interface language (English / ភាសាខ្មែរ) and
  answer language (Auto / English / ខ្មែរ), applied with **OK**, discarded with **Cancel**.
- **Model**: switch AI provider (local Ollama or cloud Claude), pick the model, and tune
  speed vs detail (document text per answer, number of sources, answer length, creativity).
  Changes apply from the next question, with no restart.
- **EN | ខ្មែរ** switch always visible in the top bar.

---

## RAG architecture: from input to output

This section follows a document and then a question all the way through the
system, naming the exact code and settings involved at each step.

<p align="center">
  <img src="architecture.svg" alt="LosRAG architecture: Next.js frontend, FastAPI backend with indexing and answering pipelines, storage in backend/data, Ollama (bge-m3 + qwen3) and optional Claude API" width="100%" />
</p>

### System overview

```mermaid
flowchart LR
    U([You in the browser]) <-->|HTTP + streaming NDJSON| FE[Next.js frontend<br/>chat · agent controls · steps · docs · projects]
    FE <-->|REST API| API[FastAPI backend<br/>app/main.py · routers/]
    API --> ING[Ingestion<br/>app/ingest.py]
    API --> AGT[Agent Runtime & Harness<br/>app/agent/ · StateGraph · ReAct]
    AGT --> RAG[Existing RAG pipeline<br/>app/rag/ · vectorstore.py]
    AGT --> TOOLS[Validated Tools<br/>rag_search · search_knowledge · calculator · code_analyzer]
    ING --> FS[(Original files<br/>data/uploads)]
    ING --> VDB[(ChromaDB<br/>vectors + text)]
    RAG --> VDB
    API <--> SQL[(SQLite app.db<br/>documents · chats · steps · projects)]
    ING <--> EMB[Ollama · bge-m3<br/>embeddings]
    RAG <--> EMB
    AGT <--> LLM[Ollama · Qwen3 4B<br/>or Claude API]
```

There are two pipelines that share the same embedding model and vector database:

| | **A. Ingestion** (once per file) | **B. Agentic Question Answering** (every question) |
|---|---|---|
| Input | A file you upload | A question (+ chat, sources, language, `agent_mode`, `web_search`) |
| Output | Searchable chunks in ChromaDB | Streamed `step` trace + `[n]` cited answer + document/web/tool sources |
| Main code | `ingest.py`, `loaders/`, `chunker.py` | `agent/` (Harness, ReAct, Tools, Nodes), `rag/`, `llm.py`, `vectorstore.py` |

---

### A. Ingestion pipeline: file → searchable knowledge

```mermaid
flowchart TD
    A[POST /upload] --> B{Checks<br/>type · size · empty}
    B -->|rejected| X[Error shown on Documents page]
    B --> C{SHA-256 already uploaded?}
    C -->|yes| D[Marked as duplicate, nothing re-indexed]
    C -->|no| E[Save file to data/uploads<br/>row in SQLite: status = processing]
    E --> F[Background task]
    F --> G[Loader for the file type]
    G --> H[Clean text<br/>Unicode NFC, line endings]
    H --> I[Chunker<br/>800 chars, 120 overlap]
    I --> J[bge-m3 embeddings<br/>batches of 16 → 1,024 numbers each]
    J --> K[(ChromaDB<br/>vector + text + metadata)]
    K --> L[SQLite: status = ready<br/>pages + chunk count]
```

1. **Upload** (`POST /upload`): the file type is checked against the supported list,
   the size against `MAX_UPLOAD_MB`, and its **SHA-256 hash** is compared with earlier
   uploads so the same file is never indexed twice. The file is saved as
   `data/uploads/<doc_id>.<ext>` and a row is created in SQLite with `status = processing`.
   The request returns immediately; the rest runs as a **background task**, and the
   Documents page polls every 2 s until the status becomes `ready` or `error`.
2. **Load** (`app/loaders/`): each file type has its own loader that returns a list of
   *pages*, each with a **location label** used later in citations:

   | Loader | What becomes a "page" | Location label |
   |---|---|---|
   | PDF (PyMuPDF; scanned pages → Tesseract OCR) | each PDF page | `page 3` |
   | Word (python-docx) | the whole document: paragraphs and tables | `document` |
   | PowerPoint (python-pptx) | each slide + speaker notes | `slide 2` |
   | Excel (openpyxl) | each sheet, rows as `Header: value \| …` | `sheet 2014` |
   | CSV | blocks of rows, as `Header: value \| …` | `rows 1–50` |
   | Images (Tesseract `khm+eng`) | the OCR text | `image` |
   | Audio / video (ffmpeg + faster-whisper) | 60-second transcript windows | `00:01:00–00:02:00` |
   | Text, Markdown, code | the whole file, indentation kept | `page 1` |
3. **Clean** (`loaders/base.py`): Unicode **NFC normalisation** (the same Khmer word
   can be stored as different code-point sequences; NFC makes them identical), unified
   line endings, trailing spaces removed, runs of blank lines collapsed.
4. **Chunk** (`chunker.py`): a *recursive character splitter* cuts each page into pieces of
   at most **800 characters** with **120 characters of overlap**, so a sentence cut at a
   border still appears whole in one chunk. It measures characters, not words, because
   **Khmer has no spaces between words**. It tries separators in order:
   paragraph `\n\n` → line `\n` → Khmer full stop `។` → `?` `!` `.` → space → anything.
   Every chunk keeps metadata: `doc_id`, `file_name`, `file_type`, `page`, `location`,
   `start_sec` (audio/video), `chunk_index`, `upload_date`.
5. **Embed** (`embeddings.py`): each chunk is sent to **bge-m3** (through Ollama) in
   batches of 16 and becomes a vector of **1,024 numbers** that represents its meaning.
   bge-m3 is multilingual, so Khmer and English text about the same topic get similar vectors.
6. **Store** (`vectorstore.py`): vectors, text and metadata go into a ChromaDB collection
   that uses **cosine distance** with an HNSW index (fast nearest-neighbour search).
   IDs are `<doc_id>:<chunk_index>`, so deleting a document removes exactly its chunks.
7. **Finish**: SQLite gets `status = ready`, the page count and the chunk count. If
   anything fails, the status becomes `error` with a readable message.

---

### B. Agentic question answering: question → ReAct → verified cited answer

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI /ask/stream
    participant H as Agent Harness & StateGraph
    participant R as RAG / ChromaDB
    participant T as Tool Executor
    participant L as LLM (Qwen3 or Claude)
    B->>A: question, conversation_id, doc_ids, answer_lang, agent_mode, web_search
    A->>H: prepare state + load SQLite history + choose language
    A-->>B: event meta (conversation id)
    H->>R: planner + initial RAG retrieval
    A-->>B: event step (planning, retrieving)
    alt fast RAG sufficient
        H->>L: grounded RAG prompt
        L-->>A: streamed tokens
        A-->>B: event token
    else insufficient context or Agent mode
        loop Reason -> Act -> Observe (max 6 iterations)
            H->>L: ReAct prompt + observations + tool schemas
            L-->>H: JSON tool call / answer / idk
            H->>T: SafetyGuard + ToolExecutor (rag_search / web / calc / code)
            T-->>H: bounded ToolResult -> ContextManager
            A-->>B: event step (reasoning, tool_call, observing)
        end
        H->>L: synthesize grounded answer from ContextManager evidence
        L-->>A: streamed tokens
        A-->>B: event token
    end
    H->>H: verify node (OutputValidator, citation check, Khmer cleanup)
    A->>A: save question, answer, sources, agent_mode, agent_steps to SQLite
    A-->>B: event done (answer + sources + agent_mode + agent_steps)
```

For deep dives into each Agent layer, see:
- [docs/architecture.md](docs/architecture.md) — Overall Agentic RAG architecture & modes
- [docs/agent-harness.md](docs/agent-harness.md) — Agent Harness components & premature-IDK guards
- [docs/tool-calling.md](docs/tool-calling.md) — Tool Registry, SafetyGuard, and built-in tools
- [docs/react-loop.md](docs/react-loop.md) — ReAct workflow graph, LoopController, and StopController

**1. Request.** The browser sends `POST /ask/stream` with:
`question`, `conversation_id` (empty = new chat), `project_id` (new chat inside a project),
`doc_ids` (only these documents; empty = all sources, from the **source picker**) and
`answer_lang` (`auto` / `en` / `km`, from **Settings → General**).

**2. Conversation and history** (`rag/pipeline.py`, `db/`). A new chat is created in SQLite
(titled with the question), or the existing one is loaded. The last `HISTORY_TURNS` (3)
question/answer pairs are read and trimmed to `HISTORY_TOKEN_BUDGET` (500 tokens), newest first,
so follow-up questions like *"and in 2014?"* make sense without making the prompt huge.

**3. Answer language** (`rag/language.py`), in this order of priority:
1. an explicit request in the question: *"… answer in Khmer"*, *"ឆ្លើយជាភាសាអង់គ្លេស"*
   (this phrase is also removed from the text used for searching);
2. the **Answer language** setting (English or ខ្មែរ);
3. otherwise the script of the question: mostly Khmer letters → Khmer, else English.

**4. Retrieve** (`rag/retrieval.py`, `vectorstore.search`).
- The question is embedded with **bge-m3**, the same model used for the documents.
  For follow-ups a second query, *previous question + this question*, is embedded too,
  and the best score per chunk is kept.
- ChromaDB returns the `TOP_K` (5) nearest chunks, filtered to the selected documents
  (`where doc_id in [...]`). Score = **cosine similarity = 1 − cosine distance**
  (1.0 = same meaning, 0 = unrelated).
- **Noise filter**: drop chunks below `MIN_SCORE` (0.35) or more than `SCORE_MARGIN` (0.15)
  below the best chunk.
- **Token budget**: keep the best chunks until `CONTEXT_TOKEN_BUDGET` (1,500 tokens) is used.
  Tokens are estimated without a tokenizer: Khmer ≈ 1.2 tokens per character, other text ≈ 0.25.
  This caps how long the model spends *reading*, the slowest part on a CPU.

**5. Preventing premature "I don't know" (`agent/nodes/`, `agent/loop/`).**
- In `rag` mode (or when no documents exist and web/math/code tools cannot act), if no chunk survives, the answer returns *"I don't know based on your documents."* **without calling the LLM**.
- In `auto` or `agent` mode, if initial RAG returns nothing (or fast RAG starts outputting *"I don't know"* while recovery tools exist), the **Agent Harness** transitions into the **ReAct loop** (`reason -> tool_call -> observe`): it can broaden `rag_search`, reformulate the query, compute expressions via `calculator`, inspect code via `code_analyzer`, or optionally query `search_knowledge` (web fallback).
- If all retrieval and tools still fail to find evidence, it honestly returns *"I don't know"* without inventing information.

**6. Build the prompt** (`rag/prompts.py`). The model receives:
- **System rules**: use only the CONTEXT; if it is not there, reply with the exact
  "I don't know" sentence; answer in the requested language; cite every fact as `[n]`;
  put code in fenced blocks copied exactly; never translate code.
- **History**: the trimmed earlier turns.
- **User message**: the numbered context, the question and the instructions:

```text
CONTEXT:
[1] (source: 2. Python.pdf, page 62)
Python functions are reusable blocks of code used to perform a specific task. …

[2] (source: 2. Python.pdf, page 65)
def fun(): #Defining a function
   print("Welcome to Cambodia")
fun() #Calling a function

QUESTION: What it function python? answer in Khmer

The CONTEXT contains code. Start with a short explanation, then show the relevant code
example from the CONTEXT in a fenced code block (```python), copied exactly, then explain it.
Answer in Khmer (ភាសាខ្មែរ). If the answer is not in the CONTEXT, reply exactly: "ខ្ញុំមិនដឹងទេ …"
```

The **code hint** is added only when a retrieved chunk looks like source code (at least
two lines matching code patterns such as `def …(`, `import`, `x = …`, `print(`), because
small models otherwise describe code in words instead of showing it.

**7. Generate** (`llm.py`). The provider is chosen in **Settings → Model**:
- **Ollama** (default, local): `qwen3:4b-instruct-2507-q4_K_M`, `temperature 0.2`,
  `num_ctx 8192`, `keep_alive 60m` (the model stays in memory), pre-loaded at server start.
  A streaming filter removes any `<think>…</think>` reasoning so it never reaches the screen.
- **Claude** (cloud): same prompt through the Anthropic API, streamed.

**8. Stream to the browser.** The response is **NDJSON**, one JSON event per line, so
agent steps and answer tokens appear live:

```json
{"type": "meta", "conversation_id": "3489…"}
{"type": "step", "step": {"node": "retrieve", "stage": "retrieving", "mode": "rag", "detail": "Retrieved 2 passage(s) from documents."}}
{"type": "token", "text": "អនុគមន៍"}
{"type": "token", "text": "ក្នុង Python …"}
{"type": "done", "answer": "…", "sources": [{"n": 2, "source_type": "document", "file_name": "2. Python.pdf", "location": "page 65", "score": 0.57}], "agent_mode": "rag", "agent_steps": []}
```

**9. Verify & post-process** (`agent/nodes/verify.py`, `rag/prompts.py`). `OutputValidator`
checks grounding, removes out-of-range `[n]` markers, runs Khmer cleanup, and uses `select_cited`
(ignoring brackets inside code like `arr[1]`) to keep only cited document, web, or tool sources.

**10. Save.** The question, answer, sources, `agent_mode`, and `agent_steps` are stored in SQLite,
so reopened chats retain their mode badge, step trace, and citations.

**11. Display** (`components/Chat.tsx`, `AgentSteps.tsx`, `SourceList.tsx`). The answer is
rendered as light Markdown with syntax-highlighted code blocks, `[n]` citation badges,
a collapsible agent trace, and clickable document/web/tool sources.

### Where the data lives

| Store | Holds | Location |
|---|---|---|
| Files | Original uploads (to open citations) | `backend/data/uploads/` |
| ChromaDB | Per chunk: 1,024-number vector, text, metadata | `backend/data/chroma/` |
| SQLite | `documents`, `conversations` (title, pinned, project), `messages` (with sources), `projects` | `backend/data/app.db` |
| Settings | Model settings changed in the app | `backend/data/model_settings.json` |
| Browser | Theme, interface language, answer language | `localStorage` |

### Built for speed on a normal laptop
Running AI on a CPU is slow, so LosRAG is tuned to avoid waiting:
- **Models stay loaded** (`OLLAMA_KEEP_ALIVE=60m`) and are **pre-loaded when the server
  starts**. This removes a ~13 s delay on the first question.
- **Token budget**: Khmer costs ~1.2 tokens per character (about 5× English), so the context
  is capped (`CONTEXT_TOKEN_BUDGET`). This fixed Khmer questions that used to overflow the
  model's context and take ~80 s just to read.
- **Noise filter**: passages scoring far below the best match are dropped.
- **Source picker**: searching only the documents you need gives smaller, sharper prompts.
- **Non-thinking model**: `qwen3:4b-instruct-2507` answers directly. It was measured
  **~4× faster** than the "thinking" `qwen3:4b` (17 s vs 64 s for the same answer).

Measured on an Intel i7-8750H (CPU only, 16 GB RAM) with the models loaded: an English answer
starts in **~12 s**, a Khmer one in **~22 s**. Long Khmer answers take longer to finish,
because Khmer text is slow to write on a CPU. With a GPU or the Claude API, answers take a few seconds.

---

## Tech stack

| Part | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, highlight.js |
| Backend API | Python 3.12, FastAPI, uvicorn (streaming NDJSON) |
| Embeddings | Ollama `bge-m3` (multilingual, 1,024 dimensions) |
| LLM | Ollama `qwen3:4b-instruct-2507-q4_K_M` (local, default) or Claude API (`claude-haiku-5-5` and others) |
| Vector database | ChromaDB (local folder) |
| App database | SQLite: documents, conversations, messages, projects |
| Loaders | PyMuPDF, python-docx, python-pptx, openpyxl, Tesseract OCR, faster-whisper + ffmpeg |
| Design | Romdoul gold palette, light/dark themes, Plus Jakarta Sans wordmark, full English/Khmer UI |

---

## Project structure

```
LosRAG/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI entry point, lifespan, CORS, router registration
│   │   ├── agent/           # Agentic RAG system
│   │   │   ├── runtime.py   # Agent execution runtime (ask / ask_stream)
│   │   │   ├── harness.py   # AgentHarness + OutputValidator
│   │   │   ├── graph.py     # LangGraph-style StateGraph workflow
│   │   │   ├── state.py     # Shared AgentState, ToolCall, ToolResult, TraceStep
│   │   │   ├── prompts.py   # ReAct & grounded answer prompts
│   │   │   ├── config.py    # AgentConfig loaded from Settings
│   │   │   ├── loop/        # react.py, controller.py, stopping.py
│   │   │   ├── tools/       # registry.py, executor.py, rag_tool.py, search_tool.py, calculator_tool.py, code_tool.py
│   │   │   ├── nodes/       # planner.py, retrieve.py, tool_call.py, observe.py, answer.py, verify.py
│   │   │   └── memory/      # context.py (ContextManager), conversation.py
│   │   ├── routers/         # HTTP routes: status, settings, documents, chat, conversations, projects
│   │   ├── rag/             # language detection, retrieval/budgeting, prompts/citations, pipeline
│   │   ├── db/              # SQLite persistence: connection, documents, conversations, projects
│   │   ├── loaders/         # pdf, docx, pptx, spreadsheet, txt/code, image (OCR), media (Whisper)
│   │   ├── schemas.py       # Pydantic request/response schemas
│   │   ├── llm.py           # Ollama / Claude providers (same interface, streaming)
│   │   ├── ollama_client.py # shared Ollama client, error hints, server lifecycle
│   │   ├── warmup.py        # background model warm-up
│   │   ├── embeddings.py    # bge-m3 via Ollama
│   │   ├── vectorstore.py   # ChromaDB search
│   │   ├── chunker.py       # Khmer-safe recursive text splitter
│   │   ├── ingest.py        # upload → load → chunk → embed → store (background)
│   │   ├── khmer.py         # Khmer prompt style and post-generation cleanup
│   │   └── config.py        # settings from .env + model settings saved from the UI
│   ├── pyproject.toml       # project metadata, pytest and ruff configuration
│   ├── tests/               # pytest suite (48 tests, runs without Ollama)
│   ├── scripts/             # terminal tools: index files, ask questions, Khmer eval
│   └── data/                # your uploads, vector DB and app.db (git-ignored)
├── frontend/
│   ├── app/                 # pages: / (chat), /documents, /projects
│   ├── components/          # AppShell, Chat, AgentSteps, AnswerText, SourceList, SourcePicker, settings/, …
│   └── lib/                 # API client, chat state, i18n + locales/ (EN/KM), theme/preferences
├── docs/                    # architecture.md, agent-harness.md, tool-calling.md, react-loop.md
├── AGENTS.md                # contributor & agent coding guide
├── architecture.svg
├── README.md
└── DEPLOYMENT.md
```

---

## Getting started

### 1. Install system tools (once)
```bash
# Ollama (runs the AI models locally): https://ollama.com/download
curl -fsSL https://ollama.com/install.sh | sh        # or: sudo pacman -S ollama
ollama serve                                          # keep running (or: systemctl start ollama)
ollama pull bge-m3
ollama pull qwen3:4b-instruct-2507-q4_K_M

# OCR + audio/video (Arch). Ubuntu: sudo apt install tesseract-ocr tesseract-ocr-khm ffmpeg
sudo pacman -S tesseract tesseract-data-khm tesseract-data-eng ffmpeg
# Khmer font, if Khmer shows as boxes: sudo pacman -S noto-fonts  (Ubuntu: fonts-noto-core)
```

### 2. Backend
First-time setup:
```bash
cd backend
uv venv --python 3.12 .venv          # or: python3.12 -m venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt   # or: pip install -r requirements.txt
cp .env.example .env                 # then edit if needed
```

Start the API (every time). Ollama must be running too:
```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8020
```
Open **http://localhost:8020/docs** to try every endpoint.
`GET /health` shows whether Ollama is reachable and which models are missing.

### 3. Frontend (local)
First-time setup:
```bash
cd frontend
npm install
cp .env.local.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8020
```

Start the site (every time, in a second terminal, with the backend running):
```bash
cd frontend
npm run dev                          # http://localhost:3000
```

### 4. Frontend on Vercel + backend on your computer
The Vercel site runs in the visitor's browser, so it cannot reach `localhost`.
Expose the local backend over HTTPS with [Tailscale Funnel](https://tailscale.com/kb/1223/funnel):

1. **Publish the backend (once).** The setting survives reboots:
   ```bash
   sudo tailscale serve reset
   sudo tailscale funnel --bg 8020
   tailscale funnel status              # must show: (Funnel on) |-- / proxy http://127.0.0.1:8020
   ```
   If Funnel is not enabled for your tailnet, the command prints a link to turn it on.
   To stop publishing: `sudo tailscale funnel --https=443 off`.

2. **Allow the Vercel site in CORS.** In `backend/.env`, then restart the backend:
   ```bash
   CORS_ORIGINS=["http://localhost:3000","https://<your-app>.vercel.app"]
   ```

3. **Point Vercel at the backend.** In Vercel → Project → Settings → Environment Variables:
   ```
   NEXT_PUBLIC_API_URL=https://<your-machine>.<your-tailnet>.ts.net
   ```
   (no trailing slash). Then **Redeploy**: `NEXT_PUBLIC_*` values are baked in at build time.

4. **Every time you use it:** just start the backend (step 2) and Ollama. Your computer must stay on.

> ⚠️ The API has no login. While Funnel is on, anyone with the URL can upload and read your documents.

---

## Configuration

Set in `backend/.env` (see `.env.example`). The **Model** values can also be changed
from **Settings → Model** in the app; those are saved to `backend/data/model_settings.json`
and take priority over `.env`.

| Setting | Default | What it does |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` (local, free) or `claude` (cloud, needs `ANTHROPIC_API_KEY`) |
| `OLLAMA_MODEL` | `qwen3:4b-instruct-2507-q4_K_M` | Local chat model |
| `CLAUDE_MODEL` | `claude-haiku-5-5` | Cloud model when `LLM_PROVIDER=claude` |
| `TOP_K` | `5` | Passages retrieved per question |
| `MIN_SCORE` | `0.35` | Ignore passages less similar than this (0–1) |
| `SCORE_MARGIN` | `0.15` | Also drop passages this far below the best one |
| `CONTEXT_TOKEN_BUDGET` | `1500` | Max document text per answer. Lower = faster |
| `HISTORY_TURNS` / `HISTORY_TOKEN_BUDGET` | `3` / `500` | How much chat history is sent |
| `LLM_TEMPERATURE` / `LLM_MAX_TOKENS` | `0.2` / `1024` | Creativity / max answer length |
| `AGENT_ENABLED` | `true` | Enable Agent Harness + ReAct loop fallback |
| `AGENT_MAX_ITERATIONS` | `6` | Maximum ReAct tool iterations per request (`1–8`) |
| `AGENT_TOOL_TIMEOUT_S` / `AGENT_TOTAL_TIMEOUT_S` | `15` / `200` | Per-tool and total agent loop timeouts (seconds) |
| `AGENT_MAX_TOOL_OUTPUT` | `4000` | Maximum characters kept from one tool output |
| `AGENT_WEB_SEARCH` / `AGENT_WEB_MAX_RESULTS` | `true` / `4` | Allow `search_knowledge` public web fallback and max results |
| `OLLAMA_KEEP_ALIVE` | `60m` | Keep models in memory between questions |
| `WARMUP` | `true` | Load models when the server starts |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `120` | Chunk size in characters (re-upload after changing) |
| `OCR_LANGUAGES` | `khm+eng` | Tesseract languages |
| `WHISPER_MODEL` | `small` | `large-v3` is best for Khmer audio (slow on CPU) |

---

## API

| Method | Path | What |
|---|---|---|
| POST | `/upload` | Upload file(s); processed in the background (`?wait=true` to wait) |
| GET | `/documents`, `/documents/{id}` | List documents / one document with status and chunk count |
| GET | `/documents/{id}/file` | Original file (used to open citations) |
| DELETE | `/documents/{id}` | Delete a document, its file and all its chunks |
| POST | `/ask` | `{question, conversation_id?, project_id?, doc_ids?, answer_lang?, top_k?, agent_mode?, web_search?}` → `{answer, sources[], conversation_id, agent_mode, agent_steps[]}` |
| POST | `/ask/stream` | Same, streamed as NDJSON events: `meta`, `step`, `token`, `done`, `error` |
| GET | `/conversations[?project_id=]` | List chats (optionally one project's) |
| GET / PATCH / DELETE | `/conversations/{id}` | Read a chat / rename, pin, move to project / delete |
| GET | `/search?q=` | Search chats by title and message text |
| GET / POST | `/projects` | List / create projects |
| GET / PATCH / DELETE | `/projects/{id}` | Read / rename or describe / delete (chats are kept) |
| GET / PUT / DELETE | `/settings/model` | Read / change / reset model settings |
| GET | `/health`, `/config` | Status, supported file types |

---

## Testing

```bash
cd backend && source .venv/bin/activate
python -m pytest -q                       # 48 automated tests, no Ollama needed
python -m scripts.index_files samples/*.txt samples/*.pdf
python -m scripts.index_files --search "តើរាជធានីរបស់កម្ពុជាគឺអ្វី?"
python -m scripts.ask                     # chat in the terminal

cd ../frontend && npx tsc --noEmit && npm run lint && npm run build
```

---

## Demo walkthrough (for a video)

A suggested flow to show LosRAG in about 4–6 minutes:

1. **Intro (problem):** AI tools are weak in Khmer, and they make up answers. LosRAG
   answers *only* from your documents, in Khmer or English, privately on your own computer.
2. **Upload:** open **Documents**, drag in a Khmer PDF, an English PowerPoint and a code
   file. Show the status going *processing → ready*.
3. **Ask in Khmer:** ask a question in Khmer and watch the answer stream in Khmer with `[1]`
   citations. Click a source to open the PDF at the cited page.
4. **Cross-language:** ask in English about the Khmer document (or the reverse). The
   answer follows the question's language. Then add *"answer in Khmer"* to an English
   question and show the reply switching to Khmer.
5. **Honesty:** ask something that is not in your files and show *"I don't know based on
   your documents."*
6. **Code:** ask "What is a function in Python?" and show the colour-highlighted code
   block and its Copy button.
7. **Choose sources:** open the picker next to the send button, tick only one file, and
   ask again. The citations now come from that file only.
8. **Organise:** create a **Project**, use the **⋯** menu to rename, pin and move a chat into
   it, then press **Ctrl+K** to search past chats.
9. **Make it yours:** **Settings → General** (dark theme, Khmer interface, then OK) and
   **Settings → Model** (switch model or provider, trade speed for detail).
10. **Under the hood:** walk through the "RAG architecture" diagrams: upload → loader →
    Khmer-safe chunking → bge-m3 embeddings → ChromaDB, then question → retrieval →
    prompt → Qwen3 / Claude → streamed answer with citations.
11. **Outro:** built with FastAPI, Next.js, Ollama and ChromaDB. The Romdoul logo and the
    full Khmer UI were made for Cambodian users.

---

## Known limits and tips
- **Speed on CPU**: a 4B model is near the limit of a laptop CPU. A working NVIDIA GPU or
  `LLM_PROVIDER=claude` makes answers several times faster.
- **Khmer quality**: small local models write weaker Khmer than large cloud models.
- **Only your documents (unless Agent Web fallback is enabled)**: questions outside your files use public web fallback only if `AGENT_WEB_SEARCH=true` and Web is toggled on; otherwise they return "I don't know".
- **Khmer OCR** (Tesseract) makes small spelling mistakes; digital PDFs work far better than scans.
- **Legacy Khmer fonts** (Limon etc.) in old PDFs are not real Unicode and come out garbled.
- **Khmer audio**: use `WHISPER_MODEL=large-v3` for better transcripts (slow on CPU).
- **Too many "I don't know"** → lower `MIN_SCORE`; **off-topic sources** → raise it.
- Changing `EMBED_MODEL` or chunk settings requires re-uploading your documents.
- **Single user, no login**: read [DEPLOYMENT.md](DEPLOYMENT.md) before putting it online.

Deployment guide: [DEPLOYMENT.md](DEPLOYMENT.md)
