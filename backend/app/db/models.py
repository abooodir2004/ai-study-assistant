"""Database tables. docs/ARCHITECTURE.md explains the full schema, later phases included."""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, TypeDecorator, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class UtcDateTime(TypeDecorator):
    """SQLite drops time zones, so put UTC back when reading."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value and value.tzinfo is None else value


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(UTC)


class DocumentStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"  # Phase 1: text extracted and cleaned. Not yet searchable.
    FAILED = "failed"


class StepStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Folder(Base):
    __tablename__ = "folders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    folder_id: Mapped[str | None] = mapped_column(
        ForeignKey("folders.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    original_filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64), unique=True)  # detects duplicates
    is_sample: Mapped[bool] = mapped_column(default=False)

    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.QUEUED, index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    warnings: Mapped[list] = mapped_column(JSON, default=list)

    unit: Mapped[str] = mapped_column(String(10), default="page")  # page | slide | section
    page_count: Mapped[int] = mapped_column(default=0)
    word_count: Mapped[int] = mapped_column(default=0)
    ocr_page_count: Mapped[int] = mapped_column(default=0)
    file_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now, index=True)
    processed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    pages: Mapped[list["Page"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="Page.number"
    )
    steps: Mapped[list["ProcessingStep"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ProcessingStep.position"
    )


class Page(Base):
    """One page, slide or section. Citations in Phase 2 point at `number`."""

    __tablename__ = "pages"
    __table_args__ = (UniqueConstraint("document_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    number: Mapped[int]
    title: Mapped[str | None] = mapped_column(String(200))
    raw_text: Mapped[str] = mapped_column(Text)  # exactly what the parser returned
    clean_text: Mapped[str] = mapped_column(Text)  # what Phase 2 will chunk
    used_ocr: Mapped[bool] = mapped_column(default=False)


class ProcessingStep(Base):
    """Real timing for one pipeline stage of one document."""

    __tablename__ = "processing_steps"
    __table_args__ = (UniqueConstraint("document_id", "stage"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    position: Mapped[int]
    stage: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default=StepStatus.PENDING)
    duration_ms: Mapped[float | None]
    detail: Mapped[str | None] = mapped_column(Text)


class Activity(Base):
    """Append-only log behind 'recent activity' and, later, learning analytics."""

    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"))
    description: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now, index=True)
