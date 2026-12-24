"""Database engine and session factory."""

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(expire_on_commit=False)


def init_engine(url: str) -> Engine:
    is_sqlite = url.startswith("sqlite")
    # timeout: wait for another writer instead of failing with "database is locked"
    args = {"check_same_thread": False, "timeout": 30} if is_sqlite else {}
    engine = create_engine(url, connect_args=args)

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _configure_sqlite(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")  # SQLite ignores them by default
            cursor.execute("PRAGMA journal_mode=WAL")  # read while the worker writes
            cursor.close()

    SessionLocal.configure(bind=engine)
    return engine


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
