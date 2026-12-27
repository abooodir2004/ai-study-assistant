"""The processing pipeline: file on disk -> clean pages -> searchable vectors.

Each stage records its own status and measured duration, which is what the pipeline
diagram in the UI shows.
"""

import logging
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ExtractionError, SearchUnavailableError
from app.db.models import (
    Chunk,
    Document,
    DocumentIndex,
    DocumentStatus,
    Page,
    ProcessingStep,
    StepStatus,
    new_id,
    now,
)
from app.db.session import SessionLocal
from app.services import preferences
from app.services.activity import log_activity
from app.services.cleaning import clean_pages, count_words
from app.services.extraction import extract
from app.services.rag.chunking import chunk_pages
from app.services.rag.engine import RagEngine
from app.services.storage import FileStorage

logger = logging.getLogger(__name__)

TEXT_STAGES = ("extract", "clean")
INDEX_STAGES = ("chunk", "metadata", "embed", "store", "search")
STAGES = TEXT_STAGES + INDEX_STAGES


def reset_steps(document: Document, stages: tuple[str, ...] = STAGES) -> None:
    """Set stages back to pending. Documents from Phase 1 also get the stages they lack."""
    existing = {step.stage: step for step in document.steps}
    for position, stage in enumerate(STAGES):
        if stage not in existing:
            document.steps.append(ProcessingStep(position=position, stage=stage))
        elif stage in stages:
            step = existing[stage]
            step.status, step.duration_ms, step.detail = StepStatus.PENDING, None, None


class Worker:
    """Runs documents one at a time in a background thread.

    One thread on purpose: PyMuPDF is not thread-safe, and SQLite allows one writer.
    With several users this would become a separate worker process and a job queue.
    """

    def __init__(self, settings: Settings, engine: RagEngine):
        self.settings = settings
        self.engine = engine
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")

    def submit(self, document_id: str, index_only: bool = False) -> None:
        """index_only keeps the extracted text and only makes new chunks and vectors."""
        self.executor.submit(process_document, document_id, self.settings, self.engine, index_only)

    def resume_unfinished(self) -> None:
        """Re-queue work that was interrupted when the server last stopped."""
        with SessionLocal() as db:
            unfinished = [DocumentStatus.QUEUED, DocumentStatus.PROCESSING]
            query = select(Document).where(Document.status.in_(unfinished))
            for document in db.scalars(query.order_by(Document.created_at)):
                logger.info("Resuming document %s", document.id)
                self.submit(document.id)

            # Documents from Phase 1 have text but were never indexed.
            query = select(Document).where(
                Document.status == DocumentStatus.READY, ~Document.index.has()
            )
            for document in list(db.scalars(query.order_by(Document.created_at))):
                logger.info("Indexing document %s for the first time", document.id)
                queue_for_indexing(document)
                db.commit()
                self.submit(document.id, index_only=True)

    def shutdown(self) -> None:
        self.executor.shutdown(wait=True, cancel_futures=True)


def queue_for_indexing(document: Document) -> None:
    document.status = DocumentStatus.QUEUED
    document.error_message = None
    reset_steps(document, INDEX_STAGES)


def process_document(
    document_id: str, settings: Settings, engine: RagEngine, index_only: bool = False
) -> None:
    with SessionLocal() as db:
        try:
            document = db.get(Document, document_id)
            if document is None:
                return
            document.status = DocumentStatus.PROCESSING
            document.error_message = None
            reset_steps(document, INDEX_STAGES if index_only else STAGES)
            _forget_index(db, engine, document_id)
            db.commit()

            if not index_only:
                _extract_and_clean(db, document, settings)
            _index(db, document, engine)

            document.status = DocumentStatus.READY
            document.processed_at = now()
            verb = "Indexed" if index_only else "Processed"
            log_activity(db, "document_processed", f"{verb} “{document.name}”", document.id)
            db.commit()
            logger.info("Document %s is ready", document.id)
        except Exception as error:
            db.rollback()
            document = db.get(Document, document_id, populate_existing=True)
            if document is None:
                logger.info("Document %s was deleted while processing", document_id)
                return
            if isinstance(error, AppError):
                message = error.message
                logger.warning("Document %s failed: %s", document_id, message)
            else:
                message = "Something went wrong while processing this file. See the server log."
                logger.exception("Document %s failed unexpectedly", document_id)
            document.status = DocumentStatus.FAILED
            document.error_message = message
            log_activity(db, "document_failed", f"Could not process “{document.name}”", document_id)
            db.commit()


def _forget_index(db: Session, engine: RagEngine, document_id: str) -> None:
    db.execute(delete(Chunk).where(Chunk.document_id == document_id))
    db.execute(delete(DocumentIndex).where(DocumentIndex.document_id == document_id))
    engine.store.delete_document(document_id)


def _extract_and_clean(db: Session, document: Document, settings: Settings) -> None:
    path = FileStorage(settings).path(document.id, document.file_type)

    with _stage(db, document, "extract") as step:
        extracted = extract(path, document.file_type, settings)
        ocr_pages = sum(p.used_ocr for p in extracted.pages)
        characters = sum(len(p.text) for p in extracted.pages)
        step.detail = f"{_plural(len(extracted.pages), extracted.unit)}, {characters:,} characters"
        if ocr_pages:
            step.detail += f", {ocr_pages} read with OCR"

    with _stage(db, document, "clean") as step:
        raw = [p.text for p in extracted.pages]
        cleaned, removed = clean_pages(raw, remove_running_lines=document.file_type == "pdf")
        words = sum(count_words(text) for text in cleaned)
        if words == 0:
            hint = " ".join(extracted.warnings)
            raise ExtractionError(f"No readable text was found in this file. {hint}".strip())
        step.detail = (
            f"{words:,} words kept, {_plural(removed, 'repeated header/footer line')} removed"
        )

    db.execute(delete(Page).where(Page.document_id == document.id))
    db.add_all(
        Page(
            document_id=document.id,
            number=number,
            title=page.title,
            raw_text=page.text.replace("\x00", ""),
            clean_text=text,
            used_ocr=page.used_ocr,
        )
        for number, (page, text) in enumerate(zip(extracted.pages, cleaned, strict=True), start=1)
    )
    document.unit = extracted.unit
    document.page_count = len(extracted.pages)
    document.word_count = words
    document.ocr_page_count = ocr_pages
    document.file_metadata = extracted.metadata
    document.warnings = extracted.warnings
    db.commit()


def _index(db: Session, document: Document, engine: RagEngine) -> None:
    options = preferences.chunking(db)
    embedder, store = engine.embedder, engine.store
    pages = db.execute(
        select(Page.number, Page.clean_text)
        .where(Page.document_id == document.id)
        .order_by(Page.number)
    ).all()

    with _stage(db, document, "chunk") as step:
        if not embedder.is_downloaded():
            step.detail = "Downloading the embedding model first (about 80 MB, only once)"
            db.commit()
        embedder.load()  # its tokenizer counts the tokens
        pieces = chunk_pages([(n, text) for n, text in pages], options, embedder.token_spans)
        if not pieces:
            raise ExtractionError("This document has no text that can be searched.")
        average = round(sum(p.token_count for p in pieces) / len(pieces))
        step.detail = f"{_plural(len(pieces), 'chunk')}, {average} tokens on average"

    with _stage(db, document, "metadata") as step:
        chunks = [
            Chunk(
                id=new_id(),
                document_id=document.id,
                position=position,
                page_number=piece.page_number,
                text=piece.text,
                token_count=piece.token_count,
            )
            for position, piece in enumerate(pieces)
        ]
        db.add_all(chunks)
        step.detail = f"Each chunk knows its document, {document.unit} number and position"

    with _stage(db, document, "embed") as step:
        vectors = embedder.embed([chunk.text for chunk in chunks])
        step.detail = f"{_plural(len(vectors), 'vector')} of {vectors.shape[1]} numbers each"

    with _stage(db, document, "store") as step:
        store.add(
            [chunk.id for chunk in chunks],
            vectors,
            [{"document_id": document.id, "page_number": c.page_number} for c in chunks],
        )
        step.detail = f"Saved in ChromaDB, which now holds {_plural(store.count(), 'vector')}"

    with _stage(db, document, "search") as step:
        # Prove it: searching for a stored vector must return a perfect match.
        hits = store.search(vectors[0], 1, [document.id])
        if not hits or hits[0][1] < 0.99:
            raise SearchUnavailableError("The new index did not pass its search test. Try again.")
        step.detail = "Test search found the document"

    db.add(
        DocumentIndex(
            document_id=document.id,
            chunk_count=len(chunks),
            strategy=options.strategy,
            chunk_size=options.chunk_size,
            chunk_overlap=options.chunk_overlap,
            embedding_model=embedder.name,
            dimensions=vectors.shape[1],
        )
    )


def _plural(count: int, word: str) -> str:
    return f"{count:,} {word}{'' if count == 1 else 's'}"


@contextmanager
def _stage(db: Session, document: Document, name: str) -> Iterator[ProcessingStep]:
    """Mark a stage running, time it, then mark it done or failed."""
    step = next(s for s in document.steps if s.stage == name)
    step.status = StepStatus.RUNNING
    db.commit()  # commit now so the UI can see it while it runs
    started = time.perf_counter()
    try:
        yield step
        step.status = StepStatus.DONE
    except Exception:
        step.status = StepStatus.FAILED
        raise
    finally:
        step.duration_ms = round((time.perf_counter() - started) * 1000, 2)
        db.commit()
