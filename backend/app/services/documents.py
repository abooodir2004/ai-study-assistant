"""Document and folder rules. API routes stay thin and call these functions."""

import logging
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.errors import ConflictError, InvalidFileError, NotFoundError
from app.db.models import Chunk, Document, DocumentStatus, Folder, Page, Source, new_id
from app.services import preferences
from app.services.activity import log_activity
from app.services.pipeline import queue_for_indexing, reset_steps
from app.services.rag.engine import RagEngine
from app.services.storage import FileStorage
from app.services.validation import file_type_from_name, validate_content

logger = logging.getLogger(__name__)

ACTIVE = (DocumentStatus.QUEUED, DocumentStatus.PROCESSING)


def create_document(
    db: Session,
    settings: Settings,
    source: BinaryIO,
    filename: str,
    folder_id: str | None = None,
    is_sample: bool = False,
) -> Document:
    """Validate and store one file. The caller then submits it to the worker."""
    filename = Path(filename.replace("\\", "/")).name[-255:]
    file_type = file_type_from_name(filename)
    storage = FileStorage(settings)
    temporary, sha256, size = storage.save_temporary(source)
    document_id = new_id()
    try:
        validate_content(temporary, file_type, settings.max_uncompressed_mb)
        existing = db.scalar(select(Document).where(Document.sha256 == sha256))
        if existing:
            raise InvalidFileError(f"Already uploaded as “{existing.name}”.")
        storage.keep(temporary, document_id, file_type)
    finally:
        temporary.unlink(missing_ok=True)

    document = Document(
        id=document_id,
        folder_id=folder_id,
        name=Path(filename).stem[:200] or "Untitled",
        original_filename=filename,
        file_type=file_type,
        size_bytes=size,
        sha256=sha256,
        is_sample=is_sample,
    )
    reset_steps(document)
    try:
        db.add(document)
        db.flush()
        log_activity(db, "document_uploaded", f"Uploaded “{document.name}”", document_id)
        db.commit()
    except IntegrityError:
        # Two identical uploads raced past the check above; the unique index caught it.
        db.rollback()
        storage.delete(document_id, file_type)
        raise InvalidFileError("This file was already uploaded.") from None
    except Exception:
        db.rollback()
        storage.delete(document_id, file_type)
        raise
    return document


def get_document(db: Session, document_id: str) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    return document


def list_documents(db: Session, folder_id: str | None, search: str | None) -> list[Document]:
    query = select(Document).options(selectinload(Document.steps))
    if folder_id == "none":
        query = query.where(Document.folder_id.is_(None))
    elif folder_id:
        query = query.where(Document.folder_id == folder_id)
    if search:
        query = query.where(Document.name.icontains(search, autoescape=True))
    return list(db.scalars(query.order_by(Document.created_at.desc())))


def list_pages(db: Session, document_id: str, offset: int, limit: int) -> tuple[int, list[Page]]:
    get_document(db, document_id)
    matching = select(Page).where(Page.document_id == document_id)
    total = db.scalar(select(func.count()).select_from(matching.subquery())) or 0
    pages = db.scalars(matching.order_by(Page.number).offset(offset).limit(limit))
    return total, list(pages)


def list_chunks(
    db: Session, engine: RagEngine, document_id: str, offset: int, limit: int
) -> tuple[int, list[dict]]:
    """Chunks with the first few numbers of their vectors, read from ChromaDB."""
    get_document(db, document_id)
    matching = select(Chunk).where(Chunk.document_id == document_id)
    total = db.scalar(select(func.count()).select_from(matching.subquery())) or 0
    chunks = list(db.scalars(matching.order_by(Chunk.position).offset(offset).limit(limit)))
    vectors = engine.store.vectors([c.id for c in chunks]) if chunks else {}
    return total, [
        {
            "position": c.position,
            "page_number": c.page_number,
            "text": c.text,
            "token_count": c.token_count,
            "vector_start": [float(x) for x in vectors[c.id][:8]] if c.id in vectors else [],
        }
        for c in chunks
    ]


def update_document(db: Session, document_id: str, changes: dict) -> Document:
    document = get_document(db, document_id)
    if changes.get("name"):
        document.name = changes["name"]
    if "folder_id" in changes:
        if changes["folder_id"] is not None:
            get_folder(db, changes["folder_id"])
        document.folder_id = changes["folder_id"]
    db.commit()
    return document


def delete_document(db: Session, settings: Settings, engine: RagEngine, document_id: str) -> None:
    document = get_document(db, document_id)
    if document.status == DocumentStatus.PROCESSING:
        raise ConflictError("This document is being processed. Delete it when that finishes.")
    file_type, name = document.file_type, document.name
    # Old answers stay, but the passages they quoted from this document are erased.
    db.execute(update(Source).where(Source.document_id == document_id).values(text=""))
    db.delete(document)  # pages, steps and chunks go with it (ON DELETE CASCADE)
    log_activity(db, "document_deleted", f"Deleted “{name}”")
    db.commit()
    engine.store.delete_document(document_id)
    FileStorage(settings).delete(document_id, file_type)


def requeue_document(db: Session, document_id: str) -> Document:
    document = get_document(db, document_id)
    if document.status in ACTIVE:
        raise ConflictError("This document is already being processed.")
    document.status = DocumentStatus.QUEUED
    document.error_message = None
    reset_steps(document)
    db.commit()
    return document


def requeue_index(db: Session, embedding_model: str, only_outdated: bool) -> list[str]:
    """Queue processed documents for new chunks and vectors. Returns their ids."""
    options = preferences.chunking(db)
    ready = select(Document).where(Document.status == DocumentStatus.READY)
    queued = []
    for document in list(db.scalars(ready.order_by(Document.created_at))):
        current = document.index and options.matches(document.index, embedding_model)
        if only_outdated and current:
            continue
        queue_for_indexing(document)
        queued.append(document.id)
    db.commit()
    return queued


def get_folder(db: Session, folder_id: str) -> Folder:
    folder = db.get(Folder, folder_id)
    if folder is None:
        raise NotFoundError("Folder not found.")
    return folder


def list_folders(db: Session) -> list[tuple[Folder, int]]:
    query = (
        select(Folder, func.count(Document.id))
        .outerjoin(Document, Document.folder_id == Folder.id)
        .group_by(Folder.id)
        .order_by(func.lower(Folder.name))
    )
    return [(folder, count) for folder, count in db.execute(query)]


def save_folder(db: Session, name: str, folder_id: str | None = None) -> Folder:
    same_name = select(Folder).where(func.lower(Folder.name) == name.lower())
    clash = db.scalar(same_name)
    if clash and clash.id != folder_id:
        raise ConflictError("A folder with this name already exists.")
    folder = get_folder(db, folder_id) if folder_id else Folder()
    folder.name = name
    db.add(folder)
    db.commit()
    return folder


def delete_folder(db: Session, folder_id: str) -> None:
    """Documents inside are kept and become unfiled (ON DELETE SET NULL)."""
    db.delete(get_folder(db, folder_id))
    db.commit()
