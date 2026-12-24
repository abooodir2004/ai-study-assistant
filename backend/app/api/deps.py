"""Shared dependencies that FastAPI passes into the endpoints."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import get_db
from app.services.pipeline import Worker


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _worker(request: Request) -> Worker:
    return request.app.state.worker


Db = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(_settings)]
PipelineWorker = Annotated[Worker, Depends(_worker)]
