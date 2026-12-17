"""Document upload, listing, download, and deletion routes."""

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from .. import db, ingest
from ..config import get_settings
from ..loaders import SUPPORTED_EXTENSIONS
from ..schemas import DocumentOut, UploadResult

router = APIRouter(tags=["documents"])


@router.post("/upload", response_model=list[UploadResult])
def upload(
    background: BackgroundTasks,
    files: list[UploadFile] = File(..., description="One or more files"),
    wait: bool = Query(False, description="Process before responding (handy for testing)"),
) -> list[UploadResult]:
    s = get_settings()
    results: list[UploadResult] = []
    for f in files:
        name = Path(f.filename or "file").name  # strip any folder path from the name
        ext = Path(name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            results.append(UploadResult(file_name=name, error=f"Unsupported file type '{ext}'."))
            continue
        try:
            tmp, size, sha = ingest.save_stream(f.file, s.max_upload_mb * 1024 * 1024)
        except ingest.UploadTooLarge as exc:
            results.append(UploadResult(file_name=name, error=str(exc)))
            continue
        if size == 0:
            tmp.unlink(missing_ok=True)
            results.append(UploadResult(file_name=name, error="File is empty."))
            continue

        existing = db.find_document_by_hash(sha)
        if existing:
            tmp.unlink(missing_ok=True)
            results.append(UploadResult(file_name=name, document=DocumentOut(**existing), duplicate=True))
            continue

        record = db.create_document(name, ext.lstrip("."), size, sha)
        path = ingest.store_file(tmp, record["id"], name)
        if wait:
            ingest.process_document(record["id"], path, name)
            record = db.get_document(record["id"])
        else:
            background.add_task(ingest.process_document, record["id"], path, name)
        results.append(UploadResult(file_name=name, document=DocumentOut(**record)))
    return results


@router.get("/documents", response_model=list[DocumentOut])
def list_documents() -> list[dict]:
    return db.list_documents()


@router.get("/documents/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: str) -> dict:
    record = db.get_document(doc_id)
    if record is None:
        raise HTTPException(404, "Document not found.")
    return record


@router.get("/documents/{doc_id}/file")
def download_document(doc_id: str) -> FileResponse:
    """The original file, so the UI can open a source (e.g. PDF at page 3)."""
    record = db.get_document(doc_id)
    if record is None:
        raise HTTPException(404, "Document not found.")
    path = ingest.stored_path(doc_id, record["file_name"])
    if not path.is_file():
        raise HTTPException(404, "File is missing on disk.")
    return FileResponse(path, filename=record["file_name"], content_disposition_type="inline")


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str) -> dict:
    if not ingest.delete_document(doc_id):
        raise HTTPException(404, "Document not found.")
    return {"deleted": doc_id}
