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

from ..embeddings import embed_texts
from ..llm import get_llm
from .language import (
    KHMER_RE,
    LANGUAGE_NAME,
    LATIN_RE,
    choose_language,
    detect_language,
    estimate_tokens,
    parse_language_request,
)
from .pipeline import AskResult, ask, ask_stream, validate_ask
from .prompts import (
    CITATION_RE,
    CODE_HINT,
    CODE_LINE_RE,
    IDK,
    LANG_HINTS,
    SYSTEM_PROMPT,
    build_messages,
    code_language,
    finish_answer,
    is_idk,
    looks_like_code,
    select_cited,
)
from .retrieval import Source, fit_budget, hits_to_sources, retrieve, trim_history

__all__ = [
    "CITATION_RE",
    "CODE_HINT",
    "CODE_LINE_RE",
    "IDK",
    "KHMER_RE",
    "LANGUAGE_NAME",
    "LANG_HINTS",
    "LATIN_RE",
    "SYSTEM_PROMPT",
    "AskResult",
    "Source",
    "ask",
    "ask_stream",
    "build_messages",
    "choose_language",
    "code_language",
    "detect_language",
    "embed_texts",
    "estimate_tokens",
    "finish_answer",
    "fit_budget",
    "get_llm",
    "hits_to_sources",
    "is_idk",
    "looks_like_code",
    "parse_language_request",
    "retrieve",
    "select_cited",
    "trim_history",
    "validate_ask",
]
