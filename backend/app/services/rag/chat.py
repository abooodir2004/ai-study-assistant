"""Answering a question: the RAG pipeline from question to checked citations.

`answer_question` is a generator. It reports each stage while it happens, and the API
sends every event to the browser immediately:

    {"type": "step", ...}       a stage finished, with its measured time
    {"type": "sources", ...}    the passages that were found
    {"type": "text", ...}       the next piece of the answer
    {"type": "done", ...}       the saved message, with checked citations
    {"type": "error", ...}      what went wrong
"""

import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.db.models import AnswerStatus, Conversation, Document, LlmCall, Message, Source, now
from app.db.session import SessionLocal
from app.schemas.api import MessageOut, SourceOut
from app.services import preferences
from app.services.activity import log_activity
from app.services.llm import Completion, LlmProvider, choose_provider
from app.services.llm.catalog import estimate_cost
from app.services.rag import prompt
from app.services.rag.citations import check_citations, without_markers
from app.services.rag.demo import demo_answer
from app.services.rag.engine import RagEngine
from app.services.rag.retrieval import OVERVIEW, PLACE, Passage, retrieve, searchable_documents

logger = logging.getLogger(__name__)

# Without a language model, these words are the only sign that a question is a follow-up.
FOLLOW_UP = re.compile(
    r"^(and|but|also|more|another|(what|how) about|tell me more|give me|show me)\b"
    r"|^(why|how)( so)?\W*$|\b(it|its|they|them|their|this|that|these|those)\b",
    re.IGNORECASE,
)
HISTORY_MESSAGES = 6  # older messages are left out, to limit tokens and cost
NOT_FOUND_TEXT = (
    "I could not find this in your documents. Try other words, or check that the right "
    "documents are selected."
)


@dataclass(frozen=True)
class Question:
    text: str
    level: prompt.Level = "beginner"
    document_ids: list[str] | None = None  # None = all documents


@dataclass
class _Draft:
    """The answer while it is being made."""

    content: str = ""
    status: AnswerStatus = AnswerStatus.ANSWERED
    provider: str = "demo"
    model: str | None = None
    steps: list[dict] = field(default_factory=list)
    passages: list[Passage] = field(default_factory=list)
    calls: list[LlmCall] = field(default_factory=list)
    cited: set[int] = field(default_factory=set)

    def step(self, stage: str, started: float, detail: str, **data) -> dict:
        duration = (time.perf_counter() - started) * 1000
        self.steps.append({"stage": stage, "duration_ms": duration, "detail": detail, **data})
        return {"type": "step", "step": self.steps[-1]}

    def used(self) -> list[tuple[int, Passage]]:
        return [(n, p) for n, p in enumerate(self.passages, start=1) if p.used]


def get_conversation(db: Session, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    return conversation


def check_can_answer(db: Session, conversation_id: str, question: Question) -> None:
    """Problems found here become a normal HTTP error, before any streaming starts."""
    get_conversation(db, conversation_id)
    if not searchable_documents(db, question.document_ids):
        raise ConflictError(
            "There is no searchable document here yet. Upload one, or wait until it is ready."
        )


def answer_question(
    engine: RagEngine, settings: Settings, conversation_id: str, question: Question
) -> Iterator[dict]:
    draft = _Draft()
    with SessionLocal() as db:
        history = _history(db, conversation_id)
        _save_question(db, conversation_id, question.text)
        try:
            yield from _answer(db, engine, settings, question, history, draft)
        except GeneratorExit:  # the browser closed the connection
            draft.status = AnswerStatus.STOPPED
            sent = {n for n, _ in draft.used()}
            draft.content, draft.cited, _ = check_citations(draft.content, sent)
            _save_answer(db, conversation_id, draft)
            raise
        except Exception as error:
            db.rollback()
            if isinstance(error, AppError):
                reason = error.message
                logger.warning("Question failed: %s", reason)
            else:
                reason = "Something went wrong while answering. See the server log."
                logger.exception("Question failed unexpectedly")
            draft.status = AnswerStatus.FAILED
            draft.steps.append({"stage": "error", "duration_ms": 0, "detail": reason})
            _save_answer(db, conversation_id, draft)
            yield {"type": "error", "message": reason}
            return
        if message := _save_answer(db, conversation_id, draft):
            saved = MessageOut.model_validate(message).model_dump(mode="json")
            yield {"type": "done", "message": saved}


def _answer(
    db: Session,
    engine: RagEngine,
    settings: Settings,
    question: Question,
    history: list[dict[str, str]],
    draft: _Draft,
) -> Iterator[dict]:
    provider = choose_provider(db, settings).provider
    options = preferences.retrieval(db)
    document_ids = searchable_documents(db, question.document_ids)
    db.commit()  # hold no database lock while waiting for models
    if provider:
        draft.provider, draft.model = provider.name, provider.model

    started = time.perf_counter()
    query, how = _search_query(provider, question.text, history, draft)
    yield draft.step("query", started, how, query=query)

    started = time.perf_counter()
    vector = engine.embedder.embed([query])[0]
    yield draft.step(
        "embed",
        started,
        f"{len(engine.embedder.token_spans(query))} tokens became {len(vector)} numbers",
        vector_start=[float(x) for x in vector[:8]],
        dimensions=len(vector),
    )

    started = time.perf_counter()
    found = retrieve(db, engine, question.text, vector, document_ids, options)
    draft.passages = found.passages
    used = draft.used()
    db.commit()
    yield draft.step(
        "search",
        started,
        _describe_search(found.method, len(draft.passages), len(used), options.min_score),
    )
    yield {
        "type": "sources",
        "sources": [
            SourceOut.model_validate(source).model_dump(mode="json") for source in _sources(draft)
        ],
    }

    if not used:
        # Nothing relevant: asking the model anyway would invite it to make something up.
        draft.status = AnswerStatus.NOT_FOUND
        draft.content = NOT_FOUND_TEXT
        if provider is None and not _is_english(question.text):
            draft.content += (
                " Demo mode understands English best. With a language model connected, "
                "questions in other languages are translated for the search."
            )
        return

    if provider is None:
        started = time.perf_counter()
        draft.content = demo_answer(engine.embedder, vector, used)
        yield {"type": "text", "text": draft.content}
        yield draft.step("generate", started, "Demo mode: sentences copied, no AI model used")
    else:
        started = time.perf_counter()
        user = prompt.user_prompt(question.text, used)
        system = prompt.system_prompt(question.level)
        messages = [*history, {"role": "user", "content": user}]
        size = len(system) + sum(len(m["content"]) for m in messages)
        sent = "1 passage" if len(used) == 1 else f"{len(used)} passages"
        yield draft.step(
            "context", started, f"{sent} and the question, {size:,} characters with instructions"
        )

        started = time.perf_counter()
        yield from _generate(provider, system, messages, draft)
        call = draft.calls[-1]
        yield draft.step(
            "generate",
            started,
            f"{call.input_tokens:,} tokens read, {call.output_tokens:,} tokens written",
        )

    started = time.perf_counter()
    draft.content, draft.cited, removed = check_citations(draft.content, {n for n, _ in used})
    if draft.status == AnswerStatus.ANSWERED and not draft.cited:
        draft.status = AnswerStatus.UNCITED
    detail = f"{len(draft.cited)} of {len(used)} passages cited"
    if removed:
        detail += f", {removed} invented citation(s) removed"
    yield draft.step("citations", started, detail)


def _search_query(
    provider: LlmProvider | None, question: str, history: list[dict[str, str]], draft: _Draft
) -> tuple[str, str]:
    """A follow-up such as "why is that?" means nothing to a search engine on its own."""
    question = " ".join(question.split())
    if not history and _is_english(question):
        return question, "Searched with your question as written"

    if provider:
        parts = []
        request = [{"role": "user", "content": prompt.rewrite_prompt(question, history)}]
        started = time.perf_counter()
        try:
            for part in provider.stream(prompt.REWRITE, request, quick=True):
                if isinstance(part, Completion):
                    _record(draft, "rewrite", provider, part, started, None)
                else:
                    parts.append(part)
        except AppError as error:
            logger.warning("Rewriting the question failed: %s", error.message)
        else:
            if rewritten := " ".join("".join(parts).split())[:500]:
                return rewritten, "The model turned your question into a search query"

    previous = [m["content"] for m in history if m["role"] == "user"]
    complete = OVERVIEW.search(question) or PLACE.search(question)
    if previous and not complete and len(question.split()) <= 8 and FOLLOW_UP.search(question):
        return f"{previous[-1]} {question}"[:1000], "Short follow-up: previous question added"
    return question, "Searched with your question as written"


def _is_english(text: str) -> bool:
    """Roughly: mostly Latin letters. Symbols such as λ in a question are fine."""
    return sum(c.isascii() for c in text) > len(text) * 0.7


def _generate(
    provider: LlmProvider, system: str, messages: list[dict[str, str]], draft: _Draft
) -> Iterator[dict]:
    """Pass the text on as it arrives, except a possible NOT_FOUND line at the start."""
    started = time.perf_counter()
    first_token_ms = None
    held: str | None = ""  # None once we know how the answer begins

    for part in provider.stream(system, messages):
        if isinstance(part, Completion):
            _record(draft, "answer", provider, part, started, first_token_ms)
            if part.cut_off:
                draft.content += "\n\n*The answer reached the length limit and stops here.*"
            continue
        if first_token_ms is None:
            first_token_ms = (time.perf_counter() - started) * 1000
        if held is not None:
            held += part
            start = held.lstrip()
            if len(start) < len(prompt.NOT_FOUND) and prompt.NOT_FOUND.startswith(start):
                continue
            if start.startswith(prompt.NOT_FOUND):
                draft.status = AnswerStatus.NOT_FOUND
                start = start.removeprefix(prompt.NOT_FOUND)
            part, held = start, None
        draft.content += part
        yield {"type": "text", "text": part}

    if held:  # the whole answer was shorter than the NOT_FOUND line
        draft.content = held
        yield {"type": "text", "text": held}
    draft.content = draft.content.strip()
    if not draft.content:
        not_found = draft.status == AnswerStatus.NOT_FOUND
        draft.content = NOT_FOUND_TEXT if not_found else "The model returned an empty answer."


def _record(
    draft: _Draft,
    purpose: str,
    provider: LlmProvider,
    completion: Completion,
    started: float,
    first_token_ms: float | None,
) -> None:
    if purpose == "answer":
        draft.model = completion.model
    draft.calls.append(
        LlmCall(
            purpose=purpose,
            provider=provider.name,
            model=completion.model,
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            cost_usd=estimate_cost(
                completion.model, completion.input_tokens, completion.output_tokens
            ),
            first_token_ms=first_token_ms,
            latency_ms=(time.perf_counter() - started) * 1000,
        )
    )


def _describe_search(method: str, found: int, used: int, min_score: float) -> str:
    passages = "1 passage" if found == 1 else f"{found} passages"
    if method == "place":
        return f"Question about a place in the text: {passages} taken from it"
    if method == "overview":
        return f"Question about the whole: {passages} taken evenly through the text"
    return f"Nearest: {passages}, {used} with a similarity of at least {min_score:.2f}"


def _history(db: Session, conversation_id: str) -> list[dict[str, str]]:
    """The last question-and-answer pairs. Failed and stopped answers are left out."""
    query = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
    pairs, asked = [], None
    for message in db.scalars(query):
        if message.role == "user":
            asked = message
        elif asked and message.status not in (AnswerStatus.FAILED, AnswerStatus.STOPPED):
            pairs += [
                {"role": "user", "content": asked.content},
                {"role": "assistant", "content": without_markers(message.content)},
            ]
            asked = None
    return pairs[-HISTORY_MESSAGES:]


def _save_question(db: Session, conversation_id: str, text: str) -> None:
    conversation = get_conversation(db, conversation_id)
    conversation.updated_at = now()
    db.add(Message(conversation_id=conversation_id, role="user", content=text))
    log_activity(db, "question_asked", f"Asked “{text}”")
    db.commit()


def _sources(draft: _Draft) -> list[Source]:
    return [
        Source(
            number=number,
            document_id=p.document_id,
            document_name=p.document_name,
            unit=p.unit,
            page_number=p.page_number,
            text=p.text,
            score=p.score,
            used=p.used,
            cited=number in draft.cited,
        )
        for number, p in enumerate(draft.passages, start=1)
    ]


def _save_answer(db: Session, conversation_id: str, draft: _Draft) -> Message | None:
    if db.get(Conversation, conversation_id, populate_existing=True) is None:
        return None  # deleted while the answer was being written
    wanted = [p.document_id for p in draft.passages]
    existing = set(db.scalars(select(Document.id).where(Document.id.in_(wanted))))
    sources = _sources(draft)
    for source in sources:
        if source.document_id not in existing:  # deleted meanwhile
            source.document_id, source.text = None, ""
    message = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=draft.content,
        status=draft.status,
        provider=draft.provider,
        model=draft.model,
        steps=draft.steps,
        sources=sources,
        calls=draft.calls,
    )
    db.add(message)
    db.commit()
    return message
