"""
Plain-text loader (.txt, .md, and source code such as .py / .js / .sql).

A text file has no pages, so the whole file becomes page 1.
"""

from pathlib import Path

from .base import LoadedDocument, LoaderError, Page, clean_text


def load_txt(path: Path) -> LoadedDocument:
    raw = path.read_bytes()

    # "utf-8-sig" = UTF-8 that also strips the invisible BOM some Windows
    # editors (Notepad) put at the start of files.
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LoaderError(
            f"'{path.name}' is not valid UTF-8 (error at byte {exc.start}). "
            "Re-save it as UTF-8 and upload again."
        ) from exc

    text = clean_text(text)
    if not text:
        raise LoaderError(f"'{path.name}' is empty.")

    return LoadedDocument(
        file_name=path.name,
        file_type=path.suffix.lower().lstrip("."),
        pages=[Page(text=text, page=1)],
    )
