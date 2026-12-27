"""Finding the passages for a question.

Normally these are the passages closest in meaning. Two kinds of question need another way,
because no passage "means" them: a place ("explain chapter 1") and the whole ("summarize this").
"""

import re
from dataclasses import dataclass
from typing import Literal

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, DocumentStatus, Page
from app.services.preferences import RetrievalPreferences
from app.services.rag.engine import RagEngine

# "Summarize the most important concepts" resembles no passage in particular.
OVERVIEW = re.compile(
    r"\b(summar\w+|overview|main (ideas?|points?|topics?)|most important"
    r"|key (concepts?|points?|ideas?)|what (is|are) (this|these|my) (documents?|files?|notes)"
    r"|(this|these|my) (documents?|files?|notes) about)\b",
    re.IGNORECASE,
)
PLACE = re.compile(r"\b(chapter|section|lecture|unit|week|part|page|slide)\s+(\d{1,4})\b", re.I)
CONTENTS_PAGE = 3  # this many different chapter headings on a page: a table of contents
WEAK_MATCH = 0.3  # an overview question only counts as one when nothing matches better
SPREAD_PASSAGES = 10


@dataclass(frozen=True)
class Passage:
    document_id: str
    document_name: str
    unit: str
    page_number: int
    text: str
    score: float
    used: bool  # good enough to be sent to the language model


@dataclass(frozen=True)
class Retrieval:
    passages: list[Passage]
    method: Literal["similar", "place", "overview"]


def searchable_documents(db: Session, wanted: list[str] | None) -> list[str]:
    """Ids of indexed documents; `wanted` limits the search to some of them."""
    query = select(Document.id).where(Document.status == DocumentStatus.READY, Document.index.has())
    if wanted is not None:
        query = query.where(Document.id.in_(wanted))
    return list(db.scalars(query.order_by(Document.created_at)))


def retrieve(
    db: Session,
    engine: RagEngine,
    question: str,
    vector: np.ndarray,
    document_ids: list[str],
    options: RetrievalPreferences,
) -> Retrieval:
    if place := PLACE.search(question):
        chunk_ids = _chunks_at(db, place.group(1).lower(), int(place.group(2)), document_ids)
        if chunk_ids:
            return Retrieval(_spread(db, engine, vector, chunk_ids), "place")

    hits = engine.store.search(vector, options.top_k, document_ids)
    if OVERVIEW.search(question) and max((score for _, score in hits), default=0) < WEAK_MATCH:
        chunk_ids = _chunk_ids(db, Chunk.document_id.in_(document_ids))
        return Retrieval(_spread(db, engine, vector, chunk_ids), "overview")
    return Retrieval(_load(db, hits, options.min_score), "similar")


def _chunk_ids(db: Session, *conditions) -> list[str]:
    """In reading order, one document after the other."""
    query = select(Chunk.id).join(Document, Document.id == Chunk.document_id).where(*conditions)
    return list(db.scalars(query.order_by(Document.created_at, Document.id, Chunk.position)))


def _chunks_at(db: Session, kind: str, number: int, document_ids: list[str]) -> list[str]:
    """Chunks of "page 3", or of "chapter 3" up to where chapter 4 begins."""
    if kind in ("page", "slide"):
        if len(document_ids) > 1:
            return []  # page 3 of which document?
        return _chunk_ids(db, Chunk.document_id.in_(document_ids), Chunk.page_number == number)

    heading = re.compile(rf"^\W*{kind}\s+(\d+)\b", re.IGNORECASE | re.MULTILINE)
    found = []
    for document_id in document_ids:
        pages = db.execute(
            select(Page.number, Page.clean_text)
            .where(Page.document_id == document_id, Page.clean_text.icontains(f"{kind} "))
            .order_by(Page.number)
        )
        headings = [(page, {int(n) for n in heading.findall(text)}) for page, text in pages]
        headings = [(page, numbers) for page, numbers in headings if len(numbers) < CONTENTS_PAGE]
        first = next((page for page, numbers in headings if number in numbers), None)
        if first is None:
            continue
        conditions = [Chunk.document_id == document_id, Chunk.page_number >= first]
        end = next((p for p, numbers in headings if p > first and number + 1 in numbers), None)
        if end is not None:
            conditions.append(Chunk.page_number < end)
        found += _chunk_ids(db, *conditions)
    return found


def _load(db: Session, hits: list[tuple[str, float]], min_score: float) -> list[Passage]:
    """Add text, page number and document name from SQLite to the ids from ChromaDB."""
    rows = db.execute(
        select(Chunk, Document)
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.id.in_([chunk_id for chunk_id, _ in hits]))
    )
    found = {chunk.id: (chunk, document) for chunk, document in rows}
    return [
        Passage(
            document_id=document.id,
            document_name=document.name,
            unit=document.unit,
            page_number=chunk.page_number,
            text=chunk.text,
            score=round(score, 4),
            used=score >= min_score,
        )
        for chunk_id, score in hits
        if chunk_id in found
        for chunk, document in [found[chunk_id]]
    ]


def _spread(
    db: Session, engine: RagEngine, vector: np.ndarray, chunk_ids: list[str]
) -> list[Passage]:
    """At most SPREAD_PASSAGES of these chunks, at equal distances, whatever their score."""
    count = min(SPREAD_PASSAGES, len(chunk_ids))
    picked = [chunk_ids[i * len(chunk_ids) // count] for i in range(count)]
    vectors = engine.store.vectors(picked) if picked else {}
    # Both vectors have length 1, so their dot product is the cosine similarity.
    return _load(db, [(i, float(vectors[i] @ vector)) for i in picked if i in vectors], -1)
