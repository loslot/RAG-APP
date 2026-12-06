"""
Word loader (.docx) using python-docx.

A .docx file has no fixed pages (page breaks depend on the screen/printer),
so we report everything as "document" with page=1. Tables are included,
one row per line, cells separated by " | ".
"""

from pathlib import Path

import docx
from docx.document import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph

from .base import LoadedDocument, LoaderError, Page, clean_text


def _iter_blocks(document: DocxDocument):
    """Yield paragraphs and tables in the order they appear in the file."""
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield Paragraph(child, document)
        elif tag == "tbl":
            yield Table(child, document)


def load_docx(path: Path) -> LoadedDocument:
    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise LoaderError(f"Could not open Word file '{path.name}': {exc}") from exc

    lines: list[str] = []
    for block in _iter_blocks(document):
        if isinstance(block, Paragraph):
            lines.append(block.text)
        else:
            for row in block.rows:
                cells = [c.text.strip() for c in row.cells]
                lines.append(" | ".join(c for c in cells if c))
            lines.append("")  # blank line after a table = paragraph break

    text = clean_text("\n".join(lines))
    if not text:
        raise LoaderError(f"'{path.name}' contains no text.")
    return LoadedDocument(
        file_name=path.name,
        file_type="docx",
        pages=[Page(text=text, page=1, label="document")],
    )
