"""
Khmer answer quality helpers.

1. KHMER_STYLE: extra system-prompt rules + a short example answer, used when
   the answer language is Khmer. Small models copy an example much more
   reliably than they follow abstract rules. It goes in the SYSTEM prompt
   (not the user message) so it is the same on every question and Ollama can
   reuse it from its prompt cache instead of re-reading it each time.

2. clean_khmer_answer(): fixes common small-model mistakes after generation:
   - stray characters from other scripts (e.g. "កម្ព차 vì" -> "កម្ព")
   - "." / ":" after Khmer text -> "។" / "៖"
   - spaces before Khmer punctuation
   Code (```fenced``` and `inline`) is never touched.
"""

import re

# ```fenced``` blocks (also an unclosed one while streaming) and `inline code`.
CODE_RE = re.compile(r"```.*?(?:```|$)|`[^`\n]*`", re.DOTALL)

KHMER_STYLE = """

Khmer writing rules (when answering in Khmer):
- Write natural, formal Khmer like a native speaker. Do not translate English word by word.
- End every sentence with "។", never with ".". Use "៖" (not ":") before a list or explanation.
- Do not put spaces between Khmer words. Use a space only between phrases, and around English words and numbers.
- For technical terms, write the Khmer term with the English term in brackets the first time, e.g. ការរៀនម៉ាស៊ីន (Machine Learning). If there is no common Khmer term, keep the English term.
- Use only Khmer script, plus English terms, numbers and code. Never write Thai, Vietnamese, Chinese, Korean or any other language.
- Put the citation before the "។", e.g. ...ឯកសារ [1]។

Example of the STYLE only (its facts are not part of the user's documents):
សំណួរ៖ តើ RAG ជាអ្វី?
ចម្លើយ៖ RAG (Retrieval-Augmented Generation) គឺជាវិធីសាស្ត្រដែលស្វែងរកព័ត៌មានពីឯកសារជាមុនសិន រួចប្រើព័ត៌មាននោះដើម្បីបង្កើតចម្លើយ [1]។ វិធីនេះជួយកាត់បន្ថយចម្លើយខុស ព្រោះម៉ូដែលឆ្លើយដោយផ្អែកលើឯកសារពិតប្រាកដ [2]។"""

# Scripts a Khmer answer should never contain. Small models sometimes "leak"
# a token from another language mid-word.
FOREIGN_SCRIPT_RE = re.compile(
    "["
    "Ѐ-ӿ"  # Cyrillic
    "؀-ۿ"  # Arabic
    "ऀ-ॿ"  # Devanagari
    "฀-໿"  # Thai, Lao
    "က-႟"  # Myanmar
    "ᄀ-ᇿ㄰-㆏가-힯"  # Korean (Hangul)
    "぀-ヿ"  # Japanese kana
    "㐀-䶿一-鿿"  # Chinese characters
    "]+"
)
# A Latin word with accented letters (Vietnamese "vì", "của"...). English
# technical terms almost never have accents.
ACCENTED_LATIN_WORD_RE = re.compile(
    r"[A-Za-zÀ-ɏḀ-ỿ]*[À-ÖØ-öø-ɏḀ-ỿ]"
    r"[A-Za-zÀ-ɏḀ-ỿ]*"
)
# Khmer letters and signs, WITHOUT Khmer digits (០-៩), so "៩.៥" stays a number.
KH = "ក-៓"
# "...ឯកសារ [1]." -> "...ឯកសារ [1]។"   (the "." must end the sentence)
PERIOD_RE = re.compile(rf"([{KH}](?:\s*\[\d+\])*)\s*\.(?=\s|$)")
# "ដូចខាងក្រោម:" -> "ដូចខាងក្រោម៖"
COLON_RE = re.compile(rf"([{KH}])\s*:(?=\s|$)")
SPACE_BEFORE_PUNCT_RE = re.compile(r"[ \t]+([។៖])")
DOUBLE_SPACE_RE = re.compile(r"[ \t]{2,}")


def strip_foreign_scripts(text: str) -> str:
    """Character-level cleanup, safe to apply to streamed pieces."""
    return FOREIGN_SCRIPT_RE.sub("", text)


def _clean_prose(text: str) -> str:
    text = strip_foreign_scripts(text)
    text = ACCENTED_LATIN_WORD_RE.sub("", text)
    text = PERIOD_RE.sub(r"\1។", text)
    text = COLON_RE.sub(r"\1៖", text)
    text = SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = text.replace("។។", "។")
    return DOUBLE_SPACE_RE.sub(" ", text)


def clean_khmer_answer(text: str) -> str:
    """Fix a finished Khmer answer; code blocks are kept exactly as they are."""
    out, last = [], 0
    for m in CODE_RE.finditer(text):
        out.append(_clean_prose(text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(_clean_prose(text[last:]))
    return "".join(out).strip()
