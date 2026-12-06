> ## 📌 Prompt: make the RAG architecture slides with Claude Code
>
> Copy everything in the box below and paste it into Claude Code, run from the `LosRAG/` folder.
> It creates `slides/LosRAG_RAG_Architecture.pptx`.

````text
Create a PowerPoint presentation (.pptx) that explains the RAG architecture of my
project LosRAG, from input to output. I will present it to an audience that includes
non-experts (teachers, classmates, judges), so it must be DETAILED but EASY TO UNDERSTAND.

## 1. Read first (do not invent anything)
- README.md: the "RAG architecture: from input to output" section, "Where the data
  lives", "Built for speed on a normal laptop", "Tech stack" and "Configuration".
- architecture.svg (the overall diagram) and frontend/app/icon.svg (Romdoul logo).
- The code, to confirm every number and name: backend/app/ingest.py, loaders/,
  chunker.py, embeddings.py, vectorstore.py, rag.py, llm.py, config.py, main.py,
  and frontend/components/Chat.tsx.
Every value on the slides (800-char chunks, 120 overlap, 1,024-dim bge-m3 vectors,
TOP_K 5, MIN_SCORE 0.35, SCORE_MARGIN 0.15, CONTEXT_TOKEN_BUDGET 1,500, history
3 turns / 500 tokens, qwen3:4b-instruct-2507, temperature 0.2, timings ~12 s / ~22 s, ...)
must match the code. If README and code disagree, use the code and tell me.

## 2. Slide outline (about 20-24 slides)
1. Title: "LosRAG: Chat with your documents in Khmer and English" + logo + my name (Lot Los).
2. The problem: AI tools are weak in Khmer, they make up answers, privacy concerns.
3. What is RAG? Simple analogy (an open-book exam: search the book first, then answer).
   Compare "LLM alone" vs "LLM + RAG" side by side.
4. The big picture: one diagram of the whole system (browser -> Next.js -> FastAPI ->
   ingestion / RAG pipeline -> ChromaDB, SQLite, files -> Ollama bge-m3 + Qwen3 / Claude).
5. Two pipelines: A. Ingestion (once per file) vs B. Question answering (every question):
   input, output, main code files.
--- Part A: Ingestion (file -> searchable knowledge), one slide per step ---
6. Step A1 Upload: type / size checks, SHA-256 duplicate check, background task, status.
7. Step A2 Load: table of loaders (PDF+OCR, Word, PowerPoint, Excel, CSV, image OCR,
   audio/video Whisper, code) and their location labels (page 3, slide 2, 00:01:00...).
8. Step A3 Clean: Unicode NFC, why the same Khmer word can have different code points.
9. Step A4 Chunk: 800 characters, 120 overlap, separator order (\n\n, \n, ។, ?, !, ., space).
   Explain WHY characters not words (Khmer has no spaces). Show a small visual of
   overlapping chunks and the metadata each chunk keeps.
10. Step A5 Embed: bge-m3 turns text into 1,024 numbers; Khmer and English about the
    same topic land close together (simple 2-D "meaning map" picture).
11. Step A6 Store: ChromaDB, cosine distance, HNSW index, IDs <doc_id>:<chunk_index>.
--- Part B: Question answering (question -> cited answer), one slide per step ---
12. Step B1 Request: what the browser sends (question, conversation_id, project_id,
    doc_ids, answer_lang).
13. Step B2 History: last 3 turns, 500-token budget, why follow-ups ("and in 2014?") work.
14. Step B3 Answer language: the 3 priority rules, with a Khmer and an English example.
15. Step B4 Retrieve: embed the question, top-5 nearest chunks, cosine score
    (1 = same meaning), filter by chosen documents.
16. Step B5 Filter + token budget: MIN_SCORE, SCORE_MARGIN, 1,500-token budget,
    Khmer ~1.2 tokens/char vs English ~0.25. Show a worked example with real scores.
17. Step B6 "I don't know" shortcut: no good chunk -> no LLM call.
18. Step B7 Build the prompt: system rules + numbered CONTEXT + history + question
    (show the real prompt example from README, and the code hint).
19. Step B8 Generate: Ollama Qwen3 (local, default) or Claude (cloud), <think> filter.
20. Step B9 Stream: NDJSON events meta / token / done, text appears word by word.
21. Step B10-11 Citations, save, display: select_cited keeps only cited [n] sources,
    saved in SQLite, click a source to open the PDF page or video second.
22. End-to-end example: ONE real question followed through every step on a single
    slide (e.g. "What is a function in Python? answer in Khmer" -> chunks found ->
    scores -> prompt -> streamed Khmer answer with [1] [2] -> source opens page 65).
23. Where the data lives + speed tricks (models kept loaded, token budget, noise filter,
    non-thinking model 4x faster, measured timings on i7-8750H CPU).
24. Limits, future work, and thank you / Q&A.

## 3. Make it easy to understand
- One idea per slide. A short title that states the point (e.g. "Chunking cuts files
  into 800-character pieces"), not just "Chunking".
- Every step slide has: a small progress bar of the whole pipeline with the current
  step highlighted, a diagram or visual, 3-5 short bullets, and a "Why?" box.
- Use diagrams made of real shapes and arrows (boxes, arrows, icons), not images of
  text and not long paragraphs. Show inputs and outputs of each step with a tiny real
  example (a real Khmer sentence, a real chunk, a real score).
- Explain every technical word the first time (embedding, vector, cosine similarity,
  token, chunk, LLM, NDJSON) in one plain sentence.
- Put code file names in small monospace text (e.g. rag.py) so experts can follow.
- Add speaker notes to EVERY slide: what to say, in simple English, 60-120 words.

## 4. Design
- 16:9. Romdoul gold as the main colour (take the exact gold from
  frontend/app/icon.svg or the frontend theme), with dark text on a light background.
  Use one colour for Part A (ingestion) and another for Part B (question answering),
  consistently.
- Readable sizes: titles >= 28 pt, body >= 16 pt, never more than ~40 words of body text.
- Use a font that renders Khmer correctly (e.g. Noto Sans Khmer) for any Khmer text.
- Consistent layout, aligned shapes, nothing overflowing or overlapping.

## 5. Check your work
- Save to slides/LosRAG_RAG_Architecture.pptx.
- Render every slide to an image (LibreOffice -> PDF -> PNG) and look at each one:
  fix overflowing text, overlapping shapes, broken Khmer, unreadable small text.
- At the end, give me the slide list with one line per slide and tell me anything
  you could not confirm from the code.
````

---

<div align="center">

<img src="frontend/app/icon.svg" width="96" alt="LosRAG logo: the Romdoul flower" />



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

It is built on **RAG (Retrieval-Augmented Generation)**: instead of letting an AI
model answer from memory (and sometimes invent things), LosRAG first *searches your
documents* for the most relevant passages and then asks the model to answer
**using only those passages**. If the answer is not in your documents, it says so:
*"I don't know based on your documents."*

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

**Ask your documents**
- Chat in **Khmer or English**; answers come back in the language you asked in,
  even when the document is in the other language. Write *"answer in Khmer"* in any
  question, or set a fixed **Answer language** in Settings.
- **Choose your sources**: search all documents, or tick only the files you want in the
  picker next to the send button.
- **Live answers**: text appears word by word, like ChatGPT or Claude.
- **Citations**: `[1]` badges plus a source list with file name, location
  (page / slide / sheet / `00:01:00–00:02:00`) and match score. Click to open the original.
- **No made-up answers**: if nothing relevant is found, the AI is not even called.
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
    U([You in the browser]) <-->|HTTP + streaming NDJSON| FE[Next.js frontend<br/>chat · documents · projects · settings]
    FE <-->|REST API| API[FastAPI backend<br/>app/main.py]
    API --> ING[Ingestion<br/>app/ingest.py]
    API --> RAG[RAG pipeline<br/>app/rag.py]
    ING --> FS[(Original files<br/>data/uploads)]
    ING --> VDB[(ChromaDB<br/>vectors + text)]
    RAG --> VDB
    API <--> SQL[(SQLite app.db<br/>documents · chats · projects)]
    ING <--> EMB[Ollama · bge-m3<br/>embeddings]
    RAG <--> EMB
    RAG <--> LLM[Ollama · Qwen3 4B<br/>or Claude API]
```

There are two pipelines that share the same embedding model and vector database:

| | **A. Ingestion** (once per file) | **B. Question answering** (every question) |
|---|---|---|
| Input | A file you upload | A question (+ chat, chosen sources, answer language) |
| Output | Searchable chunks in ChromaDB | A streamed answer with `[n]` citations and a source list |
| Main code | `ingest.py`, `loaders/`, `chunker.py` | `rag.py`, `llm.py`, `vectorstore.py` |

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

### B. Question answering: question → cited answer

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI /ask/stream
    participant S as SQLite
    participant E as bge-m3
    participant V as ChromaDB
    participant L as LLM (Qwen3 or Claude)
    B->>A: question, conversation_id, project_id, doc_ids, answer_lang
    A->>S: load or create the chat, read recent history
    A->>A: choose answer language
    A->>E: embed the question (and question + previous question)
    E-->>A: query vectors
    A->>V: nearest chunks, only in the chosen documents
    V-->>A: top-k chunks with cosine scores
    A->>A: filter weak chunks, fit token budget, build the prompt
    A-->>B: event meta (conversation id)
    A->>L: system rules + numbered context + history + question
    loop while the model writes
        L-->>A: text piece
        A-->>B: event token
    end
    A->>A: find cited [n], keep only those sources
    A->>S: save question + answer + sources
    A-->>B: event done (answer + sources)
```

**1. Request.** The browser sends `POST /ask/stream` with:
`question`, `conversation_id` (empty = new chat), `project_id` (new chat inside a project),
`doc_ids` (only these documents; empty = all sources, from the **source picker**) and
`answer_lang` (`auto` / `en` / `km`, from **Settings → General**).

**2. Conversation and history** (`rag._prepare`, `db.py`). A new chat is created in SQLite
(titled with the question), or the existing one is loaded. The last `HISTORY_TURNS` (3)
question/answer pairs are read and trimmed to `HISTORY_TOKEN_BUDGET` (500 tokens), newest first,
so follow-up questions like *"and in 2014?"* make sense without making the prompt huge.

**3. Answer language** (`rag.choose_language`), in this order of priority:
1. an explicit request in the question: *"… answer in Khmer"*, *"ឆ្លើយជាភាសាអង់គ្លេស"*
   (this phrase is also removed from the text used for searching);
2. the **Answer language** setting (English or ខ្មែរ);
3. otherwise the script of the question: mostly Khmer letters → Khmer, else English.

**4. Retrieve** (`rag.retrieve`, `vectorstore.search`).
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

**5. "I don't know" shortcut.** If no chunk survives, the answer is
*"I don't know based on your documents."* (or its Khmer version) **without calling the LLM**.

**6. Build the prompt** (`rag.build_messages`). The model receives:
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
text appears word by word:

```json
{"type": "meta", "conversation_id": "3489…"}
{"type": "token", "text": "អនុគមន៍"}
{"type": "token", "text": "ក្នុង Python …"}
{"type": "done", "answer": "…", "sources": [{"n": 2, "file_name": "2. Python.pdf", "location": "page 65", "score": 0.57, …}]}
```

**9. Post-process** (`rag.select_cited`). The answer is scanned for `[n]` markers,
ignoring anything inside code (`arr[1]` is code, not a citation). Only the sources the
answer actually cites are kept, one per file and location. If it cited nothing, all
retrieved sources are shown. An "I don't know" answer shows no sources.

**10. Save.** The question, the answer and its sources are stored in SQLite, so the chat can
be reopened, renamed, pinned, moved to a project and found with **Search**.

**11. Display** (`components/Chat.tsx`). The answer is rendered as light Markdown
(paragraphs, lists, bold, inline code), **code blocks with editor-style syntax colours**
(highlight.js) and their own Copy button, `[n]` citation badges, and a source list.
Clicking a source opens the original file **at the cited place**: PDFs at `#page=N`,
audio/video at `#t=seconds`.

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
│   │   ├── main.py          # FastAPI routes (upload, ask, chats, projects, search, settings)
│   │   ├── rag.py           # retrieve → build prompt → generate, citations, token budget
│   │   ├── llm.py           # Ollama / Claude providers (same interface, streaming)
│   │   ├── embeddings.py    # bge-m3 via Ollama
│   │   ├── vectorstore.py   # ChromaDB search
│   │   ├── chunker.py       # Khmer-safe recursive text splitter
│   │   ├── ingest.py        # upload → load → chunk → embed → store (background)
│   │   ├── db.py            # SQLite: documents, conversations, messages, projects
│   │   ├── config.py        # settings from .env + model settings saved from the UI
│   │   └── loaders/         # pdf, docx, pptx, spreadsheet, txt/code, image (OCR), media (Whisper)
│   ├── tests/               # pytest suite (runs without Ollama)
│   ├── scripts/             # terminal tools: index files, ask questions
│   └── data/                # your uploads, vector DB and app.db (git-ignored)
└── frontend/
    ├── app/                 # pages: / (chat), /documents, /projects
    ├── components/          # AppShell (sidebar), Chat, SearchDialog, SettingsDialog, …
    └── lib/                 # API client, chat state, i18n (EN/KM), theme/preferences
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
```bash
cd backend
uv venv --python 3.12 .venv          # or: python3.12 -m venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt   # or: pip install -r requirements.txt
cp .env.example .env                 # then edit if needed
uvicorn app.main:app --reload        # API on http://localhost:8000
```
Open **http://localhost:8000/docs** to try every endpoint.
`GET /health` shows whether Ollama is reachable and which models are missing.

### 3. Frontend
```bash
cd frontend
npm install
cp .env.local.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                          # http://localhost:3000
```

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
| POST | `/ask` | `{question, conversation_id?, project_id?, doc_ids?, answer_lang?, top_k?}` → `{answer, sources[], conversation_id}` |
| POST | `/ask/stream` | Same, streamed as NDJSON events: `meta`, `token`, `done`, `error` |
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
python -m pytest -q                       # 31 automated tests, no Ollama needed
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
- **Only your documents**: it is not a general chatbot. Questions outside your files get "I don't know".
- **Khmer OCR** (Tesseract) makes small spelling mistakes; digital PDFs work far better than scans.
- **Legacy Khmer fonts** (Limon etc.) in old PDFs are not real Unicode and come out garbled.
- **Khmer audio**: use `WHISPER_MODEL=large-v3` for better transcripts (slow on CPU).
- **Too many "I don't know"** → lower `MIN_SCORE`; **off-topic sources** → raise it.
- Changing `EMBED_MODEL` or chunk settings requires re-uploading your documents.
- **Single user, no login**: read [DEPLOYMENT.md](DEPLOYMENT.md) before putting it online.

Deployment guide: [DEPLOYMENT.md](DEPLOYMENT.md)
