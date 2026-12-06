"""
Loader registry: picks the right loader based on the file extension.

To support a new file type: write loaders/<type>.py with a
`load_<type>(path) -> LoadedDocument` function and add it to LOADERS.
"""

from collections.abc import Callable
from pathlib import Path

from .base import LoadedDocument, LoaderError, Page
from .docx import load_docx
from .image import load_image
from .media import load_media
from .pdf import load_pdf
from .pptx import load_pptx
from .spreadsheet import load_csv, load_xlsx
from .txt import load_txt

# Source code and config files are plain UTF-8 text.
CODE_EXTENSIONS = (
    ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".c", ".h", ".cpp", ".hpp", ".cs",
    ".go", ".rs", ".php", ".rb", ".swift", ".dart", ".r", ".sql", ".sh", ".html", ".css",
    ".scss", ".json", ".yaml", ".yml", ".toml", ".xml",
)

LOADERS: dict[str, Callable[[Path], LoadedDocument]] = {
    ".pdf": load_pdf,
    ".txt": load_txt,
    ".md": load_txt,
    **{ext: load_txt for ext in CODE_EXTENSIONS},
    ".docx": load_docx,
    ".pptx": load_pptx,
    ".xlsx": load_xlsx,
    ".csv": load_csv,
    **{ext: load_image for ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")},
    **{ext: load_media for ext in (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".mp4", ".mkv", ".mov", ".webm")},
}

SUPPORTED_EXTENSIONS = sorted(LOADERS)


def load_document(path: str | Path, original_name: str | None = None) -> LoadedDocument:
    """
    Load any supported file into a LoadedDocument.

    `original_name`: the user's file name, when the file is stored on disk
    under a different name (uploads are saved as <doc_id>.<ext>).
    """
    path = Path(path)
    if not path.is_file():
        raise LoaderError(f"File not found: {path}")

    loader = LOADERS.get(path.suffix.lower())
    if loader is None:
        raise LoaderError(
            f"Unsupported file type '{path.suffix}'. "
            f"Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    doc = loader(path)
    if original_name:
        doc.file_name = original_name
    return doc


__all__ = ["LoadedDocument", "LoaderError", "Page", "load_document", "SUPPORTED_EXTENSIONS"]
