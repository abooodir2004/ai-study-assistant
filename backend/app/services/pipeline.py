"""The processing pipeline: file on disk -> clean pages in the database.

Each stage records its own status and measured duration, which is what the pipeline
diagram in the UI shows. Phase 2 appends chunk, metadata, embed and store to STAGES.
"""

import logging
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ExtractionError
from app.db.models import Document, DocumentStatus, Page, ProcessingStep, StepStatus, now
from app.db.session import SessionLocal
from app.services.activity import log_activity
from app.services.cleaning import clean_pages, count_words
from app.services.extraction import extract
from app.services.storage import FileStorage

logger = logging.getLogger(__name__)

STAGES = ("extract", "clean")


def reset_steps(document: Document) -> None:
    document.steps = [ProcessingStep(position=i, stage=s) for i, s in enumerate(STAGES)]


class Worker:
    """Runs documents one at a time in a background thread.

    One thread on purpose: PyMuPDF is not thread-safe, and SQLite allows one writer.
    With several users this would become a separate worker process and a job queue.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")

    def submit(self, document_id: str) -> None:
        self.executor.submit(process_document, document_id, self.settings)

    def resume_unfinished(self) -> None:
        """Re-queue work that was interrupted when the server last stopped."""
        with SessionLocal() as db:
            unfinished = [DocumentStatus.QUEUED, DocumentStatus.PROCESSING]
            query = select(Document).where(Document.status.in_(unfinished))
            for document in db.scalars(query.order_by(Document.created_at)):
                logger.info("Resuming document %s", document.id)
                self.submit(document.id)

    def shutdown(self) -> None:
        self.executor.shutdown(wait=True, cancel_futures=True)


def process_document(document_id: str, settings: Settings) -> None:
    with SessionLocal() as db:
        try:
            _run(db, document_id, settings)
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


def _run(db: Session, document_id: str, settings: Settings) -> None:
    document = db.get(Document, document_id)
    if document is None:
        return
    db.execute(delete(Page).where(Page.document_id == document_id))
    document.status = DocumentStatus.PROCESSING
    document.error_message = None
    reset_steps_in_place(document)
    db.commit()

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
    document.status = DocumentStatus.READY
    document.processed_at = now()
    log_activity(db, "document_processed", f"Processed “{document.name}”", document.id)
    db.commit()
    logger.info("Document %s ready: %s pages, %s words", document.id, document.page_count, words)


def _plural(count: int, word: str) -> str:
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def reset_steps_in_place(document: Document) -> None:
    for step in document.steps:
        step.status, step.duration_ms, step.detail = StepStatus.PENDING, None, None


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
