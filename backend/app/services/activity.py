from sqlalchemy.orm import Session

from app.db.models import Activity


def log_activity(db: Session, kind: str, description: str, document_id: str | None = None) -> None:
    """Add an entry to the activity log. The caller commits."""
    db.add(Activity(kind=kind, description=description[:300], document_id=document_id))
