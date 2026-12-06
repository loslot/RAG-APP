"""
Recursive character text splitter (Khmer-safe).

WHY CHARACTERS, NOT WORDS?
Khmer writes words without spaces: "ខ្ញុំស្រលាញ់ប្រទេសកម្ពុជា" is 4 words but has
no " " at all. A word-based splitter would treat a whole Khmer paragraph as
ONE "word". So we measure size in characters and split on punctuation/newlines.

HOW IT WORKS (recursive splitting):
1. Try the "biggest" separator first ("\\n\\n" = paragraphs).
2. Pieces that already fit in chunk_size are kept; small neighbouring pieces
   are merged back together until a chunk is (almost) full.
3. A piece that is still too big is split again with the NEXT separator
   ("\\n" -> "។" -> "?" -> "!" -> "." -> " " -> "" = single characters).
So we always cut at the most "natural" boundary available.

OVERLAP: the end of chunk N is repeated at the start of chunk N+1 (up to
chunk_overlap characters), so a sentence cut at a boundary still appears
whole in at least one chunk.
"""

from dataclasses import dataclass
from datetime import datetime, timezone

from .loaders.base import LoadedDocument

# Order matters: from the most meaningful boundary to the least.
DEFAULT_SEPARATORS: list[str] = ["\n\n", "\n", "។", "?", "!", ".", " ", ""]


@dataclass
class Chunk:
    text: str
    metadata: dict[str, str | int | float]  # Chroma only accepts str/int/float/bool


class RecursiveCharacterSplitter:
    def __init__(
        self,
        chunk_size: int = 800,
        chunk_overlap: int = 120,
        separators: list[str] | None = None,
    ) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or DEFAULT_SEPARATORS

    # ---------- public ----------

    def split_text(self, text: str) -> list[str]:
        """Split one string into chunks of at most chunk_size characters."""
        chunks = self._split(text, self.separators)
        # strip whitespace at the edges and drop empty chunks
        return [c.strip() for c in chunks if c.strip()]

    # ---------- internals ----------

    def _split(self, text: str, separators: list[str]) -> list[str]:
        # 1) Pick the first separator that actually appears in the text.
        separator, remaining = "", []
        for i, sep in enumerate(separators):
            if sep == "" or sep in text:
                separator, remaining = sep, separators[i + 1 :]
                break

        pieces = self._split_keep_separator(text, separator)

        # 2) Collect pieces that fit; recurse into pieces that are too big.
        result: list[str] = []
        fitting: list[str] = []
        for piece in pieces:
            if len(piece) <= self.chunk_size:
                fitting.append(piece)
                continue
            # Flush what we have so far, then split the big piece further.
            if fitting:
                result.extend(self._merge(fitting))
                fitting = []
            if remaining:
                result.extend(self._split(piece, remaining))
            else:  # cannot split further (only happens with custom separators)
                result.append(piece)
        if fitting:
            result.extend(self._merge(fitting))
        return result

    @staticmethod
    def _split_keep_separator(text: str, separator: str) -> list[str]:
        """
        Split text but KEEP the separator at the end of each piece.
        "ក។ ខ។" split on "។" -> ["ក។", " ខ។"]   (punctuation is not lost)
        """
        if separator == "":
            return list(text)  # last resort: individual characters
        parts = text.split(separator)
        pieces = [p + separator for p in parts[:-1]] + [parts[-1]]
        return [p for p in pieces if p]

    def _merge(self, pieces: list[str]) -> list[str]:
        """
        Greedily join small pieces into chunks <= chunk_size, carrying the
        last ~chunk_overlap characters into the next chunk.
        """
        chunks: list[str] = []
        window: list[str] = []  # pieces in the chunk being built
        window_len = 0

        for piece in pieces:
            if window and window_len + len(piece) > self.chunk_size:
                # Current chunk is full -> save it.
                chunks.append("".join(window))
                # Drop pieces from the front until what's left is small enough
                # to be the overlap AND leaves room for the new piece.
                while window and (
                    window_len > self.chunk_overlap
                    or window_len + len(piece) > self.chunk_size
                ):
                    window_len -= len(window.pop(0))
            window.append(piece)
            window_len += len(piece)

        if window:
            chunks.append("".join(window))
        return chunks


def chunk_document(
    doc: LoadedDocument,
    splitter: RecursiveCharacterSplitter,
    *,
    doc_id: str,
    upload_date: str | None = None,
) -> list[Chunk]:
    """
    Split every page of a document and attach metadata to each chunk.

    We chunk PAGE BY PAGE (never across pages) so every chunk has exactly one
    page number — that's what lets us show "report.pdf, page 3" as a source.
    """
    upload_date = upload_date or datetime.now(timezone.utc).isoformat(timespec="seconds")
    chunks: list[Chunk] = []

    for page in doc.pages:
        for text in splitter.split_text(page.text):
            chunks.append(
                Chunk(
                    text=text,
                    metadata={
                        "doc_id": doc_id,  # lets us delete all chunks of a doc later
                        "file_name": doc.file_name,
                        "file_type": doc.file_type,
                        "page": page.page,
                        "location": page.label,  # "page 3", "slide 2", "00:01:00–00:02:00"
                        "start_sec": page.start_sec,  # -1 unless audio/video
                        "chunk_index": len(chunks),  # position within the document
                        "upload_date": upload_date,
                    },
                )
            )
    return chunks
