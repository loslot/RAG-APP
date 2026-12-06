"""PowerPoint loader (.pptx) using python-pptx. One slide = one page."""

from pathlib import Path

from pptx import Presentation

from .base import LoadedDocument, LoaderError, Page, clean_text


def _shape_text(shape) -> list[str]:
    """Collect text from a shape, including tables and grouped shapes."""
    lines: list[str] = []
    if shape.shape_type == 6:  # MSO_SHAPE_TYPE.GROUP
        for sub in shape.shapes:
            lines.extend(_shape_text(sub))
    if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
        lines.append(shape.text_frame.text)
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            lines.append(" | ".join(c.text.strip() for c in row.cells if c.text.strip()))
    return lines


def load_pptx(path: Path) -> LoadedDocument:
    try:
        prs = Presentation(str(path))
    except Exception as exc:
        raise LoaderError(f"Could not open PowerPoint '{path.name}': {exc}") from exc

    doc = LoadedDocument(file_name=path.name, file_type="pptx")
    for number, slide in enumerate(prs.slides, start=1):
        lines: list[str] = []
        for shape in slide.shapes:
            lines.extend(_shape_text(shape))
        # Speaker notes often contain the real explanation of a slide.
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                lines.append(f"Notes: {notes}")
        text = clean_text("\n\n".join(l for l in lines if l.strip()))
        if text:
            doc.pages.append(Page(text=text, page=number, label=f"slide {number}"))

    if not doc.pages:
        raise LoaderError(f"No text found in '{path.name}'.")
    return doc
