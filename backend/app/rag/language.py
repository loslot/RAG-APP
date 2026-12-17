"""Language detection, explicit language request parsing, and token estimation."""

import re

KHMER_RE = re.compile(r"[ក-៿᧠-᧿]")
LATIN_RE = re.compile(r"[A-Za-z]")
LANGUAGE_NAME = {"en": "English", "km": "Khmer (ភាសាខ្មែរ)"}

# "…, answer in Khmer" / "reply in English please" / "ឆ្លើយជាភាសាខ្មែរ" / "ជាភាសាអង់គ្លេស"
_EN_VERBS = r"(?:please\s+)?(?:(?:answer|reply|respond|explain|write|translate|say|tell\s+me)(?:\s+(?:it|this|that|me))?\s+)?"
LANG_REQUEST_RES = [
    re.compile(
        _EN_VERBS
        + r"(?:in|into|using)\s+(?:the\s+)?(khmer|cambodian|english)(?:\s+language)?\b(?:\s+please)?(?=\s*(?:[.!?,;:]|$))",
        re.I,
    ),
    re.compile(r"(?:សូម)?(?:ឆ្លើយ(?:តប)?|ពន្យល់|សរសេរ|បកប្រែ|និយាយ)?\s*ជា(?:ភាសា)?(ខ្មែរ|អង់គ្លេស)"),
]
_LANG_WORDS = {"khmer": "km", "cambodian": "km", "ខ្មែរ": "km", "english": "en", "អង់គ្លេស": "en"}


def detect_language(text: str) -> str:
    """Return 'km' if the text is mostly Khmer letters, else 'en'."""
    khmer, latin = len(KHMER_RE.findall(text)), len(LATIN_RE.findall(text))
    return "km" if khmer > 0 and khmer >= latin * 0.5 else "en"


def parse_language_request(question: str) -> tuple[str, str | None]:
    """
    Find an explicit "answer in <language>" request in the question.
    Returns (question without that request, 'km' | 'en' | None).
    """
    requested, cleaned = None, question
    for pattern in LANG_REQUEST_RES:
        for m in pattern.finditer(question):
            requested = _LANG_WORDS[m.group(1).lower()]
        cleaned = pattern.sub(" ", cleaned)
    cleaned = re.sub(r"\s+[.!]+(?=\s|$)", "", cleaned)  # "What is X? ." -> "What is X?"
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;:-–")
    return (cleaned or question), requested


def choose_language(question: str, answer_lang: str = "auto") -> tuple[str, str]:
    """
    Answer language priority: explicit request in the question > the user's
    setting ('en' | 'km') > the script of the question itself.
    Returns (question to search with, 'en' | 'km').
    """
    search_text, requested = parse_language_request(question)
    if requested:
        return search_text, requested
    if answer_lang in ("en", "km"):
        return search_text, answer_lang
    return search_text, detect_language(search_text)


def estimate_tokens(text: str) -> int:
    """
    Rough token count without loading a tokenizer. Measured with Qwen3:
    Khmer ~1.2 tokens per character (no merged tokens for Khmer script),
    English/Latin ~0.25 tokens per character.
    """
    khmer = len(KHMER_RE.findall(text))
    return int(khmer * 1.2 + (len(text) - khmer) * 0.25) + 1
