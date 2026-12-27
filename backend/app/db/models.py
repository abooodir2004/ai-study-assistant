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
    READY = "ready"  # text extracted, embedded and searchable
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
    index: Mapped["DocumentIndex | None"] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )


class Page(Base):
    """One page, slide or section. Citations point at `number`."""

    __tablename__ = "pages"
    __table_args__ = (UniqueConstraint("document_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    number: Mapped[int]
    title: Mapped[str | None] = mapped_column(String(200))
    raw_text: Mapped[str] = mapped_column(Text)  # exactly what the parser returned
    clean_text: Mapped[str] = mapped_column(Text)  # what gets split into chunks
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


class DocumentIndex(Base):
    """How a document was indexed. No row means that it is not searchable."""

    __tablename__ = "document_indexes"

    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_count: Mapped[int]
    strategy: Mapped[str] = mapped_column(String(20))
    chunk_size: Mapped[int]
    chunk_overlap: Mapped[int]
    embedding_model: Mapped[str] = mapped_column(String(100))
    dimensions: Mapped[int]
    indexed_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now)


class Chunk(Base):
    """A passage of one page. Its vector is stored in ChromaDB under the same id."""

    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]  # order inside the document, from 0
    page_number: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int]


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now, index=True)

    messages: Mapped[list["Message"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="Message.id"
    )


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    NOT_FOUND = "not_found"  # the documents do not contain the answer
    UNCITED = "uncited"  # the model answered without pointing at a passage
    STOPPED = "stopped"  # the user closed the connection
    FAILED = "failed"  # the provider returned an error


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now, index=True)

    # Only answers use the fields below.
    status: Mapped[str | None] = mapped_column(String(20))
    provider: Mapped[str | None] = mapped_column(String(20))
    model: Mapped[str | None] = mapped_column(String(100))
    steps: Mapped[list] = mapped_column(JSON, default=list)  # measured RAG stages

    sources: Mapped[list["Source"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="Source.number"
    )
    calls: Mapped[list["LlmCall"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="LlmCall.id"
    )


class Source(Base):
    """A passage that was retrieved for an answer.

    It keeps its own copy of the text, because re-indexing replaces the chunks and an old
    answer must still show what it was based on. Deleting the document erases the copy.
    """

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), index=True
    )
    number: Mapped[int]  # [S1], [S2] ... in the answer
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), index=True
    )
    document_name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(10))
    page_number: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    score: Mapped[float]
    used: Mapped[bool]  # sent to the model; False = below the minimum score
    cited: Mapped[bool] = mapped_column(default=False)


class LlmCall(Base):
    """Tokens, time and cost of one request to a language model."""

    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), index=True
    )
    purpose: Mapped[str] = mapped_column(String(20))  # rewrite | answer
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(100))
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost_usd: Mapped[float | None]  # None = we do not know this model's price
    first_token_ms: Mapped[float | None]
    latency_ms: Mapped[float]


class Setting(Base):
    """Choices made on the Settings page. API keys are never stored here."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


class Activity(Base):
    """Append-only log behind 'recent activity' and, later, learning analytics."""

    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"))
    description: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now, index=True)
