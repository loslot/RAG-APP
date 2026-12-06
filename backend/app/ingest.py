"""
Indexing pipeline for one uploaded file:
    save to disk -> load -> chunk -> embed -> store in Chroma

Runs in the background after /upload returns, because big PDFs or videos
can take minutes. The document's `status` column tells the frontend how
it's going: processing -> ready | error.
"""

import hashlib
import logging
import shutil
import tempfile
from pathlib import Path
from typing import BinaryIO

from . import db, vectorstore
from .chunker import RecursiveCharacterSplitter, chunk_document
from .config import get_settings
from .embeddings import embed_texts
from .loaders import LoaderError, load_document
from .ollama_client import OllamaUnavailable

log = logging.getLogger(__name__)


class UploadTooLarge(ValueError):
    pass


def save_stream(src: BinaryIO, max_bytes: int) -> tuple[Path, int, str]:
    """
    Copy an upload to a temp file in 1 MB pieces (never the whole file in
    RAM), computing its size and SHA-256 hash on the way.
    The hash lets us detect when the same file is uploaded twice.
    """
    tmp_dir = get_settings().uploads_dir / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    sha, size = hashlib.sha256(), 0
    with tempfile.NamedTemporaryFile(dir=tmp_dir, delete=False) as out:
        tmp_path = Path(out.name)
        while piece := src.read(1024 * 1024):
            size += len(piece)
            if size > max_bytes:
                out.close()
                tmp_path.unlink(missing_ok=True)
                raise UploadTooLarge(f"File is larger than {max_bytes // (1024 * 1024)} MB.")
            sha.update(piece)
            out.write(piece)
    return tmp_path, size, sha.hexdigest()


def stored_path(doc_id: str, file_name: str) -> Path:
    """Uploads are stored as <doc_id><ext> so names never clash."""
    return get_settings().uploads_dir / f"{doc_id}{Path(file_name).suffix.lower()}"


def store_file(tmp_path: Path, doc_id: str, file_name: str) -> Path:
    dest = stored_path(doc_id, file_name)
    shutil.move(tmp_path, dest)
    return dest


def process_document(doc_id: str, path: Path, file_name: str) -> None:
    """Load, chunk, embed and store one document. Never raises."""
    s = get_settings()
    try:
        doc = load_document(path, original_name=file_name)
        splitter = RecursiveCharacterSplitter(s.chunk_size, s.chunk_overlap)
        record = db.get_document(doc_id)
        chunks = chunk_document(doc, splitter, doc_id=doc_id, upload_date=record["upload_date"])
        if not chunks:
            raise LoaderError("No text chunks could be created from this file.")

        embeddings = embed_texts([c.text for c in chunks])
        vectorstore.add_chunks(chunks, embeddings)
        db.update_document(
            doc_id, status="ready", num_pages=len(doc.pages), num_chunks=len(chunks), error=None
        )
        log.info("Indexed %s: %d pages, %d chunks", file_name, len(doc.pages), len(chunks))
    except (LoaderError, OllamaUnavailable) as exc:
        _fail(doc_id, str(exc))
    except Exception as exc:  # unexpected bug: log full traceback
        log.exception("Failed to index %s", file_name)
        _fail(doc_id, f"Unexpected error: {exc}")


def _fail(doc_id: str, message: str) -> None:
    try:
        vectorstore.delete_document(doc_id)  # remove partially stored chunks
    except Exception:
        log.exception("Cleanup failed for %s", doc_id)
    db.update_document(doc_id, status="error", error=message)


def delete_document(doc_id: str) -> bool:
    """Delete chunks, the stored file and the DB row. False if not found."""
    record = db.get_document(doc_id)
    if record is None:
        return False
    vectorstore.delete_document(doc_id)
    stored_path(doc_id, record["file_name"]).unlink(missing_ok=True)
    db.delete_document(doc_id)
    return True
