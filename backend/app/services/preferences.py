"""Choices the user makes on the Settings page, stored in the `settings` table."""

from typing import Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.db.models import DocumentIndex, Setting

T = TypeVar("T", bound=BaseModel)


class ChunkingPreferences(BaseModel):
    """Changing any of these means that documents must be indexed again."""

    model_config = ConfigDict(extra="forbid")

    strategy: Literal["sentence", "fixed"] = "sentence"
    # The embedding model reads at most 256 tokens and ignores the rest, so a larger
    # chunk would contain text that search can never find.
    chunk_size: int = Field(default=200, ge=40, le=250)
    chunk_overlap: int = Field(default=40, ge=0, le=120)

    @model_validator(mode="after")
    def _overlap_fits(self):
        if self.chunk_overlap > self.chunk_size // 2:
            raise ValueError("The overlap can be at most half of the chunk size")
        return self

    def matches(self, index: DocumentIndex, embedding_model: str) -> bool:
        return (
            index.strategy == self.strategy
            and index.chunk_size == self.chunk_size
            and index.chunk_overlap == self.chunk_overlap
            and index.embedding_model == embedding_model
        )


class RetrievalPreferences(BaseModel):
    """These apply to the next question, without indexing again."""

    model_config = ConfigDict(extra="forbid")

    top_k: int = Field(default=5, ge=1, le=12)
    # Chosen with scripts/measure_retrieval.py: every answerable test question passes.
    min_score: float = Field(default=0.2, ge=0, le=0.9)


class LlmPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["demo", "anthropic", "openai", "compatible"]
    model: str = Field(default="", max_length=100)


def load(db: Session, kind: type[T]) -> T | None:
    row = db.get(Setting, kind.__name__)
    return kind.model_validate(row.value) if row else None


def save(db: Session, preferences: BaseModel) -> None:
    db.merge(Setting(key=type(preferences).__name__, value=preferences.model_dump()))
    db.commit()


def chunking(db: Session) -> ChunkingPreferences:
    return load(db, ChunkingPreferences) or ChunkingPreferences()


def retrieval(db: Session) -> RetrievalPreferences:
    return load(db, RetrievalPreferences) or RetrievalPreferences()
