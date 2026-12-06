"""
Shared data types for all loaders.

Every loader (pdf.py, txt.py, later docx.py ...) turns a file into the SAME
shape: a LoadedDocument containing a list of Pages. The rest of the pipeline
(chunker, embeddings, ...) never needs to know which file type it came from.
"""

import re
import unicodedata
from dataclasses import dataclass, field


@dataclass
class Page:
    """
    One "location" inside a document: a PDF page, a slide, a sheet, a block
    of CSV rows, or a time window of an audio/video transcript.
    """

    text: str
    page: int  # 1-based page/slide/sheet number (0 for audio/video)
    # Human-readable location shown in sources, e.g. "page 3", "slide 2",
    # "sheet Sales", "00:01:00–00:02:00". Defaults to "page N".
    label: str = ""
    start_sec: float = -1.0  # start time for audio/video (-1 = not media)

    def __post_init__(self) -> None:
        if not self.label:
            self.label = f"page {self.page}"


@dataclass
class LoadedDocument:
    file_name: str  # e.g. "report.pdf"
    file_type: str  # e.g. "pdf", "txt"
    pages: list[Page] = field(default_factory=list)

    @property
    def total_chars(self) -> int:
        return sum(len(p.text) for p in self.pages)


class LoaderError(Exception):
    """Raised when a file can't be read. The message is safe to show to users."""


def clean_text(text: str) -> str:
    """
    Normalize extracted text so chunking and embedding behave consistently.

    - NFC normalization: Khmer (and accented Latin) characters can be stored
      as different code-point sequences that LOOK identical. NFC picks one
      canonical form, so the same word always becomes the same bytes.
    - Unify line endings, drop trailing spaces, collapse 3+ blank lines to 1.
    """
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")  # NUL bytes sometimes appear in bad PDFs
    text = re.sub(r"[ \t]+\n", "\n", text)  # trailing spaces at end of lines
    text = re.sub(r"\n{3,}", "\n\n", text)  # keep paragraph breaks, drop extras
    return text.strip()


def format_timestamp(seconds: float) -> str:
    """83.4 -> '00:01:23'"""
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"
