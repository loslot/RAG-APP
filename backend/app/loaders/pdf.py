"""
PDF loader using PyMuPDF (imported as `pymupdf`).

Why PyMuPDF instead of pypdf? It extracts complex scripts like Khmer
(stacked consonants / subscripts) more reliably and is much faster.

Pages without a text layer (scanned pages) are sent to OCR if Tesseract is
installed. Note: some older Khmer PDFs use "legacy" fonts (e.g. Limon) whose
glyphs don't map to real Unicode; their text comes out as Latin garbage.
"""

import io
from pathlib import Path

import pymupdf
from PIL import Image

from .base import LoadedDocument, LoaderError, Page, clean_text
from .ocr import ocr_available, ocr_image

OCR_DPI = 300  # higher DPI = better OCR, but slower


def _ocr_page(pdf_page: pymupdf.Page) -> str:
    pixmap = pdf_page.get_pixmap(dpi=OCR_DPI)
    image = Image.open(io.BytesIO(pixmap.tobytes("png")))
    return ocr_image(image)


def load_pdf(path: Path) -> LoadedDocument:
    try:
        pdf = pymupdf.open(path)
    except Exception as exc:  # pymupdf raises various error types
        raise LoaderError(f"Could not open PDF '{path.name}': {exc}") from exc

    if pdf.needs_pass:
        pdf.close()
        raise LoaderError(f"PDF '{path.name}' is password-protected.")

    can_ocr = ocr_available()
    doc = LoadedDocument(file_name=path.name, file_type="pdf")
    with pdf:
        for index, pdf_page in enumerate(pdf):
            # sort=True orders text blocks top-to-bottom, left-to-right.
            text = clean_text(pdf_page.get_text("text", sort=True))
            if not text and can_ocr:
                text = _ocr_page(pdf_page)  # scanned page -> OCR
            if text:  # skip blank pages
                doc.pages.append(Page(text=text, page=index + 1))

    if not doc.pages:
        hint = "" if can_ocr else " It may be a scanned PDF; install Tesseract for OCR."
        raise LoaderError(f"No text found in '{path.name}'.{hint}")
    return doc
