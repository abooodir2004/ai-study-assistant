"""Dashboard numbers. All of them are counted from the database when asked."""

from collections import Counter
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Activity, Conversation, Document, DocumentStatus, Message, now
from app.schemas.api import DashboardOut, DayCount, TypeCount

CHART_DAYS = 14


def build_dashboard(db: Session) -> DashboardOut:
    ready = Document.status == DocumentStatus.READY
    by_status = dict(
        db.execute(select(Document.status, func.count()).group_by(Document.status)).all()
    )
    pages, words = db.execute(
        select(
            func.coalesce(func.sum(Document.page_count), 0),
            func.coalesce(func.sum(Document.word_count), 0),
        ).where(ready)
    ).one()

    # The server runs on the student's own computer, so its time zone is theirs.
    today = now().astimezone().date()
    first_day = today - timedelta(days=CHART_DAYS - 1)
    per_day: Counter = Counter()
    recent = select(Document.processed_at, Document.page_count).where(
        ready, Document.processed_at >= now() - timedelta(days=CHART_DAYS + 1)
    )
    for processed_at, page_count in db.execute(recent):
        per_day[processed_at.astimezone().date()] += page_count

    by_type = select(Document.file_type, func.count()).group_by(Document.file_type)
    days = [first_day + timedelta(days=i) for i in range(CHART_DAYS)]
    return DashboardOut(
        documents=sum(by_status.values()),
        pages=pages,
        words=words,
        processing=by_status.get(DocumentStatus.QUEUED, 0)
        + by_status.get(DocumentStatus.PROCESSING, 0),
        failed=by_status.get(DocumentStatus.FAILED, 0),
        questions_asked=db.scalar(select(func.count()).where(Message.role == "user")) or 0,
        quizzes_generated=None,
        learning_progress=None,
        pages_by_day=[DayCount(day=d, pages=per_day[d]) for d in days],
        documents_by_type=[
            TypeCount(file_type=t, documents=n)
            for t, n in db.execute(by_type.order_by(func.count().desc()))
        ],
        recent_documents=list(
            db.scalars(
                select(Document)
                .options(selectinload(Document.steps))
                .order_by(Document.created_at.desc())
                .limit(5)
            )
        ),
        recent_conversations=list(
            db.scalars(select(Conversation).order_by(Conversation.updated_at.desc()).limit(5))
        ),
        recent_activity=list(db.scalars(select(Activity).order_by(Activity.id.desc()).limit(8))),
    )
