from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import AppSettings, Db, PipelineWorker
from app.core.config import BACKEND_DIR
from app.core.errors import InvalidFileError
from app.schemas.api import DashboardOut, DocumentOut, SystemOut
from app.services import documents, ocr
from app.services.dashboard import build_dashboard
from app.services.validation import SUPPORTED_TYPES

router = APIRouter(tags=["system"])

SAMPLE_DIR = BACKEND_DIR / "sample_data"


@router.get("/health")
def health(db: Db):
    db.execute(select(1))
    return {"status": "ok"}


@router.get("/system", response_model=SystemOut)
def system_info(settings: AppSettings, db: Db):
    """Non-secret facts about this installation. API keys must never be added here."""
    ocr_status = ocr.status(settings)
    return SystemOut(
        phase=2,
        database=db.get_bind().dialect.name,
        max_upload_mb=settings.max_upload_mb,
        max_files_per_upload=settings.max_files_per_upload,
        max_pages_per_document=settings.max_pages_per_document,
        supported_types=list(SUPPORTED_TYPES),
        ocr_available=ocr_status.available,
        ocr_detail=ocr_status.detail,
    )


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Db):
    return build_dashboard(db)


@router.post("/samples", response_model=list[DocumentOut], status_code=202)
def load_samples(db: Db, settings: AppSettings, worker: PipelineWorker):
    """Add the bundled sample documents. They go through the same real pipeline."""
    added = []
    for path in sorted(p for p in SAMPLE_DIR.iterdir() if p.suffix[1:] in SUPPORTED_TYPES):
        with path.open("rb") as file:
            try:
                document = documents.create_document(db, settings, file, path.name, is_sample=True)
            except InvalidFileError:
                continue  # already loaded
        added.append(DocumentOut.model_validate(document))
        worker.submit(document.id)
    return added
