"""The shapes of API requests and responses. Pydantic validates both directions."""

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
FolderName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class FromDb(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StepOut(FromDb):
    stage: str
    status: str
    duration_ms: float | None
    detail: str | None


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
