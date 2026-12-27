"""Application entry point: builds the FastAPI app and connects the pieces."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import conversations, documents, folders, preferences, system
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import guard_request
from app.db import models  # noqa: F401  (importing registers the tables)
from app.db.session import Base, init_engine
from app.services.pipeline import Worker
from app.services.rag.embeddings import Embedder
from app.services.rag.engine import RagEngine

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, embedder: Embedder | None = None) -> FastAPI:
    """Tests pass a small fake `embedder`; the real one is a neural network."""
    settings = settings or get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.upload_dir.mkdir(parents=True, exist_ok=True)
        engine = init_engine(settings.resolved_database_url)
        Base.metadata.create_all(engine)
        app.state.engine = RagEngine(settings, embedder)
        app.state.worker = Worker(settings, app.state.engine)
        app.state.worker.resume_unfinished()
        yield
        app.state.worker.shutdown()
        engine.dispose()

    app = FastAPI(title="AI Study Assistant API", version="0.2.0", lifespan=lifespan)
    app.state.settings = settings

    # The middleware added last runs first: host check, then CORS, then guard_request.
    @app.middleware("http")
    async def _guard(request: Request, call_next):
        return await guard_request(request, call_next, settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.hosts)

    @app.exception_handler(AppError)
    async def _app_error(_request: Request, error: AppError):
        return JSONResponse({"detail": error.message}, error.status_code)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, error: Exception):
        logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=error)
        return JSONResponse({"detail": "Something went wrong on the server."}, 500)

    for module in (system, documents, folders, conversations, preferences):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
