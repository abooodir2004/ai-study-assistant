"""AI Chat: conversations and the streaming answer."""

import json
from collections.abc import Iterator

import anyio
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import AppSettings, Db, Engine
from app.db.models import Conversation
from app.schemas.api import ConversationDetail, ConversationIn, ConversationOut, QuestionIn
from app.services.rag import chat

router = APIRouter(prefix="/conversations", tags=["chat"])


class AnswerStream(StreamingResponse):
    """Sends events as lines of JSON, and always closes the generator behind them.

    When the browser disconnects, the framework stops asking for events but leaves the
    generator open. Closing it is what lets chat.py save the unfinished answer.
    """

    def __init__(self, events: Iterator[dict]):
        super().__init__(
            (json.dumps(event, ensure_ascii=False) + "\n" for event in events),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )
        self.events = events

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):  # finish this even though we were cancelled
                await run_in_threadpool(self.events.close)


@router.get("", response_model=list[ConversationOut])
def list_conversations(db: Db):
    return db.scalars(select(Conversation).order_by(Conversation.updated_at.desc())).all()


@router.post("", response_model=ConversationOut, status_code=201)
def create_conversation(body: ConversationIn, db: Db):
    conversation = Conversation(title=body.title)
    db.add(conversation)
    db.commit()
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, db: Db):
    return chat.get_conversation(db, conversation_id)


@router.patch("/{conversation_id}", response_model=ConversationOut)
def rename_conversation(conversation_id: str, body: ConversationIn, db: Db):
    conversation = chat.get_conversation(db, conversation_id)
    conversation.title = body.title
    db.commit()
    return conversation


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, db: Db):
    db.delete(chat.get_conversation(db, conversation_id))
    db.commit()


@router.post("/{conversation_id}/messages")
def ask(conversation_id: str, body: QuestionIn, db: Db, engine: Engine, settings: AppSettings):
    """Ask a question. The answer arrives as a stream with one JSON object per line.

    The event types are described in services/rag/chat.py.
    """
    question = chat.Question(body.question, body.level, body.document_ids)
    chat.check_can_answer(db, conversation_id, question)
    return AnswerStream(chat.answer_question(engine, settings, conversation_id, question))
