from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile

from app.api.deps import AppSettings, Db, Engine, PipelineWorker
from app.core.errors import InvalidFileError
from app.schemas.api import (
    ChunkList,
    DocumentOut,
    DocumentUpdate,
    PageList,
    RejectedFile,
    UploadResult,
)
from app.services import documents as service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=UploadResult, status_code=202)
def upload_documents(
    db: Db,
    settings: AppSettings,
    worker: PipelineWorker,
    files: Annotated[list[UploadFile], File()],
    folder_id: Annotated[str | None, Form()] = None,
):
    """Upload one or more files. Bad files are reported without blocking the good ones.

    Returns 202 (accepted): processing continues in the background, so poll the document.
    """
    if len(files) > settings.max_files_per_upload:
        raise InvalidFileError(f"Upload at most {settings.max_files_per_upload} files at once.")
    if folder_id:
        service.get_folder(db, folder_id)

    accepted, rejected = [], []
    for file in files:
        filename = file.filename or "unnamed"
        try:
            document = service.create_document(db, settings, file.file, filename, folder_id or None)
        except InvalidFileError as error:
            rejected.append(RejectedFile(filename=filename, reason=error.message))
            continue
        accepted.append(DocumentOut.model_validate(document))
        worker.submit(document.id)
    return UploadResult(accepted=accepted, rejected=rejected)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    db: Db,
    folder_id: Annotated[str | None, Query(description="Folder id, or 'none' for unfiled")] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
):
    return service.list_documents(db, folder_id, search)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: Db):
    return service.get_document(db, document_id)


@router.get("/{document_id}/pages", response_model=PageList)
def get_pages(
    document_id: str,
    db: Db,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """Extracted text, both raw and cleaned, a few pages at a time."""
    total, items = service.list_pages(db, document_id, offset, limit)
    return {"total": total, "items": items}


@router.get("/{document_id}/chunks", response_model=ChunkList)
def get_chunks(
    document_id: str,
    db: Db,
    engine: Engine,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """The passages that search works with, and the start of each vector."""
    total, items = service.list_chunks(db, engine, document_id, offset, limit)
    return {"total": total, "items": items}


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(document_id: str, body: DocumentUpdate, db: Db):
    """Rename a document or move it to another folder."""
    return service.update_document(db, document_id, body.model_dump(exclude_unset=True))


@router.post("/{document_id}/reprocess", response_model=DocumentOut, status_code=202)
def reprocess_document(document_id: str, db: Db, worker: PipelineWorker):
    """Run the pipeline again, for example after installing Tesseract."""
    document = service.requeue_document(db, document_id)
    response = DocumentOut.model_validate(document)
    worker.submit(document_id)
    return response


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: str, db: Db, settings: AppSettings, engine: Engine):
    service.delete_document(db, settings, engine, document_id)
