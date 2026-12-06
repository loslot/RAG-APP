"""Image loader (.png, .jpg, .jpeg, .webp, .bmp, .tif): text via OCR."""

from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .base import LoadedDocument, LoaderError, Page
from .ocr import ocr_image


def load_image(path: Path) -> LoadedDocument:
    try:
        with Image.open(path) as img:
            text = ocr_image(img)
    except UnidentifiedImageError as exc:
        raise LoaderError(f"'{path.name}' is not a valid image.") from exc

    if not text:
        raise LoaderError(f"No text could be read from image '{path.name}'.")
    return LoadedDocument(
        file_name=path.name,
        file_type=path.suffix.lower().lstrip("."),
        pages=[Page(text=text, page=1, label="image")],
    )
