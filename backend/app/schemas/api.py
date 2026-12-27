"""The shapes of API requests and responses. Pydantic validates both directions."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.services.preferences import ChunkingPreferences, RetrievalPreferences

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
FolderName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class FromDb(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StepOut(FromDb):
    stage: str
    status: str
    duration_ms: float | None
    detail: str | None


class IndexOut(FromDb):
    """How the document was split and embedded."""

    chunk_count: int
    strategy: str
    chunk_size: int
    chunk_overlap: int
    embedding_model: str
    dimensions: int


class DocumentOut(FromDb):
    id: str
    folder_id: str | None
    name: str
    original_filename: str
    file_type: str
    size_bytes: int
    is_sample: bool
    status: str
    error_message: str | None
    warnings: list[str]
    unit: str
    page_count: int
    word_count: int
    ocr_page_count: int
    file_metadata: dict[str, str]
    created_at: datetime
    processed_at: datetime | None
    steps: list[StepOut]
    index: IndexOut | None  # None = not searchable


class DocumentUpdate(BaseModel):
    """Only the fields that are sent are changed; folder_id: null means 'no folder'."""

    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    folder_id: str | None = None


class RejectedFile(BaseModel):
    filename: str
    reason: str


class UploadResult(BaseModel):
    accepted: list[DocumentOut]
    rejected: list[RejectedFile]


class PageOut(FromDb):
    number: int
    title: str | None
    raw_text: str
    clean_text: str
    used_ocr: bool


class PageList(BaseModel):
    total: int
    items: list[PageOut]


class ChunkOut(BaseModel):
    position: int
    page_number: int
    text: str
    token_count: int
    vector_start: list[float]  # the first 8 numbers


class ChunkList(BaseModel):
    total: int
    items: list[ChunkOut]


class FolderIn(BaseModel):
    name: FolderName


class FolderOut(FromDb):
    id: str
    name: str
    document_count: int = 0


class ActivityOut(FromDb):
    id: int
    kind: str
    document_id: str | None
    description: str
    created_at: datetime


class DayCount(BaseModel):
    day: date
    pages: int


class TypeCount(BaseModel):
    file_type: str
    documents: int


class ConversationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Name


class ConversationOut(FromDb):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class SourceOut(FromDb):
    number: int
    document_id: str | None  # None = the document was deleted
    document_name: str
    unit: str
    page_number: int
    text: str
    score: float
    used: bool
    cited: bool


class LlmCallOut(FromDb):
    purpose: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    first_token_ms: float | None
    latency_ms: float


class AnswerStep(BaseModel):
    stage: str
    duration_ms: float
    detail: str
    query: str | None = None  # stage "query": what was searched for
    vector_start: list[float] | None = None  # stage "embed"
    dimensions: int | None = None


class MessageOut(FromDb):
    id: int
    role: str
    content: str
    created_at: datetime
    status: str | None
    provider: str | None
    model: str | None
    steps: list[AnswerStep]
    sources: list[SourceOut]
    calls: list[LlmCallOut]


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    document_ids: Annotated[list[str], Field(min_length=1, max_length=500)] | None = None


class ProviderOption(BaseModel):
    id: str
    label: str
    ready: bool
    problem: str | None
    models: list[dict[str, str]]  # empty = the user types a model name


class LlmSettingsOut(BaseModel):
    provider: str
    model: str
    problem: str | None  # why answers use demo mode although a provider is selected
    demo: bool
    providers: list[ProviderOption]


class RagSettingsOut(BaseModel):
    chunking: ChunkingPreferences
    retrieval: RetrievalPreferences
    embedding_model: str
    embedding_downloaded: bool
    dimensions: int
    max_tokens: int
    vectors: int
    indexed_documents: int
    outdated_documents: int
    indexing: int


class IndexingStarted(BaseModel):
    documents: int


class DashboardOut(BaseModel):
    documents: int
    pages: int
    words: int
    processing: int
    failed: int
    # None = the feature does not exist yet, which is different from a real zero.
    questions_asked: int | None
    quizzes_generated: int | None
    learning_progress: float | None
    pages_by_day: list[DayCount]
    documents_by_type: list[TypeCount]
    recent_documents: list[DocumentOut]
    recent_conversations: list[ConversationOut]
    recent_activity: list[ActivityOut]


class SystemOut(BaseModel):
    phase: int
    database: str
    max_upload_mb: int
    max_files_per_upload: int
    max_pages_per_document: int
    supported_types: list[str]
    ocr_available: bool
    ocr_detail: str
