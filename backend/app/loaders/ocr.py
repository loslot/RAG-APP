"""
OCR helper (Optical Character Recognition = reading text out of images).

Uses Tesseract, which supports Khmer via the "khm" language pack.
System install (Arch):    sudo pacman -S tesseract tesseract-data-khm tesseract-data-eng
System install (Ubuntu):  sudo apt install tesseract-ocr tesseract-ocr-khm
"""

import shutil

from PIL import Image

from ..config import get_settings
from .base import LoaderError, clean_text


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_image(image: Image.Image) -> str:
    """Return the text found in a PIL image ('' if none)."""
    if not ocr_available():
        raise LoaderError(
            "OCR needs Tesseract, which is not installed. "
            "Install 'tesseract' + the Khmer language data ('khm')."
        )
    import pytesseract  # imported lazily: only needed for OCR

    langs = get_settings().ocr_languages
    try:
        text = pytesseract.image_to_string(image.convert("RGB"), lang=langs)
    except pytesseract.TesseractError as exc:
        raise LoaderError(
            f"Tesseract failed (languages '{langs}' installed?): {exc}"
        ) from exc
    return clean_text(text)
