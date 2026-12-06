"""
RAG = Retrieval-Augmented Generation:
  1. RETRIEVE: embed the question, find the top-k most similar chunks.
  2. AUGMENT:  put those chunks into the prompt as numbered "context".
  3. GENERATE: ask the LLM to answer USING ONLY that context, citing [1], [2]...

Guard rails against made-up answers ("hallucinations"):
- If no chunk is similar enough (score < MIN_SCORE), we answer "I don't know"
  WITHOUT calling the LLM at all.
- The prompt tells the model to say the "I don't know" sentence when the
  context doesn't contain the answer.
"""

import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass

from . import db
from .config import get_settings
from .embeddings import embed_texts
from .khmer import CODE_RE, KHMER_STYLE, clean_khmer_answer, strip_foreign_scripts
from .llm import Message, get_llm, strip_think
from .vectorstore import SearchHit, search

IDK = {
    "en": "I don't know based on your documents.",
    "km": "ខ្ញុំមិនដឹងទេ ដោយផ្អែកលើឯកសាររបស់អ្នក។",
}
LANGUAGE_NAME = {"en": "English", "km": "Khmer (ភាសាខ្មែរ)"}

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using ONLY the user's documents.

Rules:
1. Use only the information in the CONTEXT. Do not use outside knowledge.
2. If the CONTEXT does not contain the answer, reply with exactly this sentence and nothing else:
   English question: "{idk_en}"
   Khmer question: "{idk_km}"
3. Answer in the language named at the end of the user's message (normally the language of the question). This is true even if the context is in another language. Never translate code.
4. After each fact, cite its source number in square brackets, e.g. [1] or [2][3].
5. Be concise and clear. Do not mention "the context" in your answer.
6. Code: when the CONTEXT has a code example related to the question, ALWAYS show it.
   Put code in a fenced Markdown block with its language, e.g. ```python ... ```.
   Copy code from the CONTEXT exactly (same names and indentation). Put citations after the block, never inside it."""

# Extra instruction added to the question when a retrieved passage contains
# code: small local models otherwise tend to describe the code in words only.
CODE_HINT = (
    "The CONTEXT contains code. Start with a short explanation, then show the relevant "
    "code example from the CONTEXT in a fenced code block (```{lang}), copied exactly, "
    "then explain what it does. Leave out program output that is mixed into the code."
)

CITATION_RE = re.compile(r"\[(\d+)\]")
# CODE_RE (from khmer.py): ```fenced``` blocks and `inline code`; "[0]" in there is code, not a citation.

# A line that looks like source code (Python, JS/TS, Java/C-like, SQL, shell).
CODE_LINE_RE = re.compile(
    r"""^\s*(?:
        (?:async\s+)?def\s+\w+\s*\( | class\s+\w+ | import\s+\w | from\s+[\w.]+\s+import\b
      | return\b | (?:el)?if\s.+:\s*(?:\#.*)?$ | else\s*: | for\s.+\sin\s.+:\s*(?:\#.*)?$ | while\s.+: | try\s*: | except\b
      | print\s*\( | lambda\b | [\w.]+\(.*\)\s*(?:\#.*)?$ | [\w.\[\]]+\s*[+\-*/]?=\s*\S
      | (?:function|const|let|var)\s+\w | console\.log\( | \#include\b | (?:public|private|static)\s
      | (?:SELECT|INSERT|UPDATE|CREATE)\s
    )""",
    re.VERBOSE,  # case-sensitive: prose like "If you want:" must not count
)
LANG_HINTS = [
    ("python", re.compile(r"^\s*(def |import |from \S+ import|print\(|elif )", re.M)),
    ("javascript", re.compile(r"(console\.log\(|^\s*(const|let|function) )", re.M)),
    ("sql", re.compile(r"^\s*(SELECT|INSERT|UPDATE|CREATE) ", re.M | re.I)),
]


def looks_like_code(text: str) -> bool:
    """At least 2 lines that look like code (prose rarely matches twice)."""
    return sum(1 for line in text.splitlines() if CODE_LINE_RE.match(line)) >= 2


def code_language(text: str, file_name: str = "") -> str:
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    by_ext = {"py": "python", "js": "javascript", "ts": "typescript", "java": "java", "sql": "sql",
              "c": "c", "cpp": "cpp", "go": "go", "rs": "rust", "html": "html", "css": "css"}
    if ext in by_ext:
        return by_ext[ext]
    for lang, pattern in LANG_HINTS:
        if pattern.search(text):
            return lang
    return ""
KHMER_RE = re.compile(r"[ក-៿᧠-᧿]")
LATIN_RE = re.compile(r"[A-Za-z]")


@dataclass
class Source:
    n: int  # citation number used in the answer: [n]
    doc_id: str
    file_name: str
    page: int
    location: str  # "page 3", "slide 2", "00:01:00–00:02:00"
    start_sec: float
    score: float
    snippet: str


def detect_language(text: str) -> str:
    """'km' if the text is mostly Khmer letters, else 'en'."""
    khmer, latin = len(KHMER_RE.findall(text)), len(LATIN_RE.findall(text))
    return "km" if khmer > 0 and khmer >= latin * 0.5 else "en"


# "…, answer in Khmer" / "reply in English please" / "ឆ្លើយជាភាសាខ្មែរ" / "ជាភាសាអង់គ្លេស"
_EN_VERBS = r"(?:please\s+)?(?:(?:answer|reply|respond|explain|write|translate|say|tell\s+me)(?:\s+(?:it|this|that|me))?\s+)?"
LANG_REQUEST_RES = [
    (re.compile(_EN_VERBS + r"(?:in|into|using)\s+(?:the\s+)?(khmer|cambodian|english)(?:\s+language)?\b(?:\s+please)?(?=\s*(?:[.!?,;:]|$))", re.I), None),
    (re.compile(r"(?:សូម)?(?:ឆ្លើយ(?:តប)?|ពន្យល់|សរសេរ|បកប្រែ|និយាយ)?\s*ជា(?:ភាសា)?(ខ្មែរ|អង់គ្លេស)"), None),
]
_LANG_WORDS = {"khmer": "km", "cambodian": "km", "ខ្មែរ": "km", "english": "en", "អង់គ្លេស": "en"}


def parse_language_request(question: str) -> tuple[str, str | None]:
    """
    Find an explicit "answer in <language>" request in the question.
    Returns (question without that request, 'km' | 'en' | None).
    """
    requested, cleaned = None, question
    for pattern, _ in LANG_REQUEST_RES:
        for m in pattern.finditer(question):
            requested = _LANG_WORDS[m.group(1).lower()]
        cleaned = pattern.sub(" ", cleaned)
    cleaned = re.sub(r"\s+[.!]+(?=\s|$)", "", cleaned)  # "What is X? ." -> "What is X?"
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;:-–")
    return (cleaned or question), requested


def choose_language(question: str, answer_lang: str = "auto") -> tuple[str, str]:
    """
    Answer language: explicit request in the question > the user's setting
    (answer_lang 'en' | 'km') > the language the question is written in.
    Returns (question to search with, 'en' | 'km').
    """
    search_text, requested = parse_language_request(question)
    if requested:
        return search_text, requested
    if answer_lang in ("en", "km"):
        return search_text, answer_lang
    return search_text, detect_language(search_text)


def is_idk(answer: str) -> bool:
    a = answer.strip().lower()
    return any(phrase.lower().rstrip(".។") in a for phrase in IDK.values())


# ---------------- 1. Retrieve ----------------

def retrieve(
    question: str, history: list[dict], top_k: int, doc_ids: list[str] | None = None
) -> list[SearchHit]:
    """
    Find the best chunks. For follow-up questions like "and in 2014?" the
    question alone is too vague, so we ALSO search with the previous user
    question prepended, then keep the best score for each chunk.
    """
    s = get_settings()
    queries = [question]
    previous = [m["content"] for m in history if m["role"] == "user"]
    if previous:
        queries.append(f"{previous[-1]}\n{question}")

    best: dict[str, SearchHit] = {}
    for vector in embed_texts(queries):
        for hit in search(vector, top_k, doc_ids):
            if hit.id not in best or hit.score > best[hit.id].score:
                best[hit.id] = hit

    hits = sorted(best.values(), key=lambda h: h.score, reverse=True)
    if not hits:
        return []
    # Drop weak chunks: below MIN_SCORE, or far behind the best one. Fewer
    # chunks = shorter prompt = faster answer, and less noise for the model.
    floor = max(s.min_score, hits[0].score - s.score_margin)
    return fit_budget([h for h in hits if h.score >= floor][:top_k], s.context_token_budget)


def estimate_tokens(text: str) -> int:
    """
    Rough token count without loading a tokenizer. Measured with Qwen3:
    Khmer ~1.2 tokens per character (no merged tokens for Khmer script),
    English/Latin ~0.25 tokens per character.
    """
    khmer = len(KHMER_RE.findall(text))
    return int(khmer * 1.2 + (len(text) - khmer) * 0.25) + 1


def fit_budget(hits: list[SearchHit], budget: int) -> list[SearchHit]:
    """
    Keep the best chunks until the token budget is used up. On a CPU the
    LLM reads only ~60 tokens/s, so the prompt size decides the wait time.
    The best chunk is always kept (shortened if it alone is too long).
    """
    kept, used = [], 0
    for h in hits:
        cost = estimate_tokens(h.text)
        if used + cost <= budget:
            kept.append(h)
            used += cost
        elif not kept:  # best chunk alone is too long: cut it to fit
            ratio = budget / cost
            kept.append(SearchHit(h.id, h.text[: max(200, int(len(h.text) * ratio))], h.metadata, h.score))
            break
        else:
            break
    return kept


def trim_history(history: list[dict], budget: int) -> list[dict]:
    """Keep the most recent messages that fit the budget; shorten long answers."""
    kept, used = [], 0
    for m in reversed(history):
        content = m["content"]
        cost = estimate_tokens(content)
        if cost > budget // 2:  # one long answer shouldn't eat the whole budget
            content = content[: int(len(content) * (budget // 2) / cost)] + "…"
            cost = estimate_tokens(content)
        if used + cost > budget:
            break
        kept.append({**m, "content": content})
        used += cost
    kept.reverse()
    # The chat must start with a user turn.
    while kept and kept[0]["role"] != "user":
        kept.pop(0)
    return kept


# ---------------- 2. Augment ----------------

def hits_to_sources(hits: list[SearchHit]) -> list[Source]:
    return [
        Source(
            n=i,
            doc_id=str(h.metadata.get("doc_id", "")),
            file_name=str(h.metadata.get("file_name", "?")),
            page=int(h.metadata.get("page", 0)),
            location=str(h.metadata.get("location", f"page {h.metadata.get('page', '?')}")),
            start_sec=float(h.metadata.get("start_sec", -1)),
            score=h.score,
            snippet=h.text[:300],
        )
        for i, h in enumerate(hits, start=1)
    ]


def build_messages(
    question: str, hits: list[SearchHit], history: list[dict], lang: str
) -> tuple[str, list[Message]]:
    system = SYSTEM_PROMPT.format(idk_en=IDK["en"], idk_km=IDK["km"])
    if lang == "km":
        system += KHMER_STYLE
    context = "\n\n".join(
        f"[{i}] (source: {h.metadata.get('file_name')}, {h.metadata.get('location')})\n{h.text}"
        for i, h in enumerate(hits, start=1)
    )
    code_hits = [h for h in hits if looks_like_code(h.text)]
    code_hint = ""
    if code_hits:
        first = code_hits[0]
        code_hint = CODE_HINT.format(lang=code_language(first.text, str(first.metadata.get("file_name", "")))) + "\n"
    user = (
        f"CONTEXT:\n{context}\n\n"
        f"QUESTION: {question}\n\n"
        f"{code_hint}"
        f"Answer in {LANGUAGE_NAME[lang]}. If the answer is not in the CONTEXT, "
        f'reply exactly: "{IDK[lang]}"'
    )
    # Earlier turns (without their context) so follow-up questions make sense.
    past: list[Message] = [{"role": m["role"], "content": m["content"]} for m in history]
    return system, [*past, {"role": "user", "content": user}]


def finish_answer(raw: str, lang: str) -> str:
    """Remove hidden reasoning; for Khmer, also fix stray scripts and punctuation."""
    answer = strip_think(raw)
    if lang == "km":
        answer = clean_khmer_answer(answer)
    return answer or IDK[lang]


def select_cited(answer: str, sources: list[Source]) -> list[Source]:
    """
    Keep only sources the answer actually cites. If the model cited nothing,
    keep them all (better to show too many sources than none).
    One entry per (file, location), so the same page isn't listed twice.
    """
    if is_idk(answer):
        return []
    cited = {int(n) for n in CITATION_RE.findall(CODE_RE.sub(" ", answer))}
    chosen = [s for s in sources if s.n in cited] or sources
    seen, unique = set(), []
    for s in chosen:
        key = (s.doc_id, s.location)
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique


# ---------------- 3. Generate ----------------

@dataclass
class AskResult:
    answer: str
    sources: list[dict]
    conversation_id: str | None


def _prepare(
    question: str,
    conversation_id: str | None,
    top_k: int | None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
):
    """Shared first half of ask() and ask_stream()."""
    s = get_settings()
    question = question.strip()
    if not question:
        raise ValueError("Question is empty.")
    if doc_ids is not None and not doc_ids:
        raise ValueError("Select at least one source, or search all sources.")

    if conversation_id:
        if db.get_conversation(conversation_id) is None:
            raise LookupError(f"Conversation '{conversation_id}' not found.")
    else:
        if project_id and db.get_project(project_id) is None:
            raise LookupError(f"Project '{project_id}' not found.")
        conversation_id = db.create_conversation(question, project_id)["id"]

    history = db.get_messages(conversation_id, limit=s.history_turns * 2) if s.history_turns else []
    history = trim_history(history, s.history_token_budget)
    search_text, lang = choose_language(question, answer_lang)
    hits = retrieve(search_text, history, top_k or s.top_k, doc_ids)
    return question, conversation_id, history, lang, hits


def ask(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
) -> AskResult:
    question, conv_id, history, lang, hits = _prepare(
        question, conversation_id, top_k, project_id, doc_ids, answer_lang
    )

    if not hits:  # nothing relevant -> don't even call the LLM
        answer, sources = IDK[lang], []
    else:
        system, messages = build_messages(question, hits, history, lang)
        answer = finish_answer(get_llm().generate(system, messages), lang)
        sources = [asdict(x) for x in select_cited(answer, hits_to_sources(hits))]

    db.add_message(conv_id, "user", question)
    db.add_message(conv_id, "assistant", answer, sources)
    return AskResult(answer=answer, sources=sources, conversation_id=conv_id)


def ask_stream(
    question: str,
    conversation_id: str | None = None,
    top_k: int | None = None,
    project_id: str | None = None,
    doc_ids: list[str] | None = None,
    answer_lang: str = "auto",
) -> Iterator[dict]:
    """
    Same as ask(), but yields events while the answer is being written:
      {"type": "meta",  "conversation_id": ...}
      {"type": "token", "text": "..."}           (many times)
      {"type": "done",  "answer": ..., "sources": [...]}
      {"type": "error", "message": ...}          (if something fails)
    """
    question, conv_id, history, lang, hits = _prepare(
        question, conversation_id, top_k, project_id, doc_ids, answer_lang
    )
    yield {"type": "meta", "conversation_id": conv_id}

    if not hits:
        answer, sources = IDK[lang], []
        yield {"type": "token", "text": answer}
    else:
        system, messages = build_messages(question, hits, history, lang)
        parts: list[str] = []
        for text in get_llm().stream(system, messages):
            parts.append(text)
            # Live text: drop foreign-script junk now; the full cleanup
            # (punctuation etc.) is in the final "done" answer, which the UI shows.
            if lang == "km":
                text = strip_foreign_scripts(text)
            if text:
                yield {"type": "token", "text": text}
        answer = finish_answer("".join(parts), lang)
        sources = [asdict(x) for x in select_cited(answer, hits_to_sources(hits))]

    db.add_message(conv_id, "user", question)
    db.add_message(conv_id, "assistant", answer, sources)
    yield {"type": "done", "answer": answer, "sources": sources, "conversation_id": conv_id}
