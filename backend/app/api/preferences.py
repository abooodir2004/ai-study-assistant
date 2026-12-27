"""The Settings page: search settings and the language model. Keys are never returned."""

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import AppSettings, Db, Engine, PipelineWorker
from app.core.errors import ConflictError
from app.db.models import Document, DocumentIndex, DocumentStatus
from app.schemas.api import IndexingStarted, LlmSettingsOut, ProviderOption, RagSettingsOut
from app.services import documents, preferences
from app.services.llm import choose_provider, problem_with
from app.services.llm.catalog import CLAUDE_MODELS
from app.services.preferences import ChunkingPreferences, LlmPreferences, RetrievalPreferences

router = APIRouter(prefix="/settings", tags=["settings"])

PROVIDERS = {
    "demo": "Demo mode, no AI model",
    "anthropic": "Anthropic Claude",
    "openai": "OpenAI",
    "compatible": "Other OpenAI-compatible server",
}


@router.get("/search", response_model=RagSettingsOut)
def get_search_settings(db: Db, engine: Engine):
    chunking = preferences.chunking(db)
    indexes = db.scalars(select(DocumentIndex)).all()
    working = Document.status.in_([DocumentStatus.QUEUED, DocumentStatus.PROCESSING])
    return RagSettingsOut(
        chunking=chunking,
        retrieval=preferences.retrieval(db),
        embedding_model=engine.embedder.name,
        embedding_downloaded=engine.embedder.is_downloaded(),
        dimensions=engine.embedder.dimensions,
        max_tokens=engine.embedder.max_tokens,
        vectors=engine.store.count(),
        indexed_documents=len(indexes),
        outdated_documents=sum(not chunking.matches(i, engine.embedder.name) for i in indexes),
        indexing=db.scalar(select(func.count()).select_from(Document).where(working)) or 0,
    )


@router.put("/search/chunking", response_model=RagSettingsOut)
def set_chunking(body: ChunkingPreferences, db: Db, engine: Engine):
    """Applies to new documents. Call /search/reindex to update the existing ones."""
    preferences.save(db, body)
    return get_search_settings(db, engine)


@router.put("/search/retrieval", response_model=RagSettingsOut)
def set_retrieval(body: RetrievalPreferences, db: Db, engine: Engine):
    preferences.save(db, body)
    return get_search_settings(db, engine)


@router.post("/search/reindex", response_model=IndexingStarted, status_code=202)
def reindex(db: Db, engine: Engine, worker: PipelineWorker, only_outdated: bool = True):
    """Split and embed documents again, without extracting their text again."""
    ids = documents.requeue_index(db, engine.embedder.name, only_outdated)
    for document_id in ids:
        worker.submit(document_id, index_only=True)
    return IndexingStarted(documents=len(ids))


@router.get("/llm", response_model=LlmSettingsOut)
def get_llm_settings(db: Db, settings: AppSettings):
    choice = choose_provider(db, settings)
    options = []
    for provider, label in PROVIDERS.items():
        # Any valid model name: here we only want to know whether the key is there.
        example = next(iter(CLAUDE_MODELS)) if provider == "anthropic" else "any"
        problem = problem_with(LlmPreferences(provider=provider, model=example), settings)
        models = CLAUDE_MODELS.values() if provider == "anthropic" else ()
        options.append(
            ProviderOption(
                id=provider,
                label=label,
                ready=problem is None,
                problem=problem,
                models=[{"id": m.id, "label": m.label} for m in models],
            )
        )
    return LlmSettingsOut(
        provider=choice.preferences.provider,
        model=choice.preferences.model,
        problem=choice.problem,
        demo=choice.provider is None,
        providers=options,
    )


@router.put("/llm", response_model=LlmSettingsOut)
def set_llm(body: LlmPreferences, db: Db, settings: AppSettings):
    if problem := problem_with(body, settings):
        raise ConflictError(problem)
    preferences.save(db, body)
    return get_llm_settings(db, settings)


@router.post("/llm/check", status_code=204)
def check_llm(db: Db, settings: AppSettings):
    """Ask the provider whether the key and the model work. Generates no text, costs nothing."""
    choice = choose_provider(db, settings)
    if choice.provider is None:
        raise ConflictError(choice.problem or "Demo mode is selected, so there is nothing to test.")
    choice.provider.check()
