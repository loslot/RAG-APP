"""Prompt construction, code-block hints, answer cleanup, and citation selection."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from ..khmer import CODE_RE, KHMER_STYLE, clean_khmer_answer
from ..llm import Message, strip_think
from ..vectorstore import SearchHit
from .language import LANGUAGE_NAME

if TYPE_CHECKING:
    from .retrieval import Source

IDK = {
    "en": "I don't know based on your documents.",
    "km": "ខ្ញុំមិនដឹងទេ ដោយផ្អែកលើឯកសាររបស់អ្នក។",
}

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

# Extra instruction added when a retrieved passage contains code so small local
# models show the code block rather than only summarizing it in prose.
CODE_HINT = (
    "The CONTEXT contains code. Start with a short explanation, then show the relevant "
    "code example from the CONTEXT in a fenced code block (```{lang}), copied exactly, "
    "then explain what it does. Leave out program output that is mixed into the code."
)

CITATION_RE = re.compile(r"\[(\d+)\]")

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
    """Return True if at least 2 lines look like source code."""
    return sum(1 for line in text.splitlines() if CODE_LINE_RE.match(line)) >= 2


def code_language(text: str, file_name: str = "") -> str:
    """Guess syntax highlighting language from file extension or content."""
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    by_ext = {
        "py": "python",
        "js": "javascript",
        "ts": "typescript",
        "java": "java",
        "sql": "sql",
        "c": "c",
        "cpp": "cpp",
        "go": "go",
        "rs": "rust",
        "html": "html",
        "css": "css",
    }
    if ext in by_ext:
        return by_ext[ext]
    for lang, pattern in LANG_HINTS:
        if pattern.search(text):
            return lang
    return ""


def is_idk(answer: str) -> bool:
    """Return True if the answer expresses 'I don't know based on your documents'."""
    a = answer.strip().lower()
    return any(phrase.lower().rstrip(".។") in a for phrase in IDK.values())


def build_messages(
    question: str, hits: list[SearchHit], history: list[dict], lang: str
) -> tuple[str, list[Message]]:
    """Build system prompt and conversation messages with numbered context."""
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
        code_hint = (
            CODE_HINT.format(lang=code_language(first.text, str(first.metadata.get("file_name", ""))))
            + "\n"
        )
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
    keep them all. Deduplicate by (source_type, url or doc_id, location).
    """
    if is_idk(answer):
        return []
    cited = {int(n) for n in CITATION_RE.findall(CODE_RE.sub(" ", answer))}
    chosen = [s for s in sources if s.n in cited] or sources
    seen: set[tuple[str, str, str, str]] = set()
    unique: list[Source] = []
    for s in chosen:
        extra = s.snippet[:80] if s.source_type == "tool" else ""
        key = (s.source_type, s.url or s.doc_id, s.location, extra)
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique
