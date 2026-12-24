from fastapi import APIRouter

from app.api.deps import Db
from app.schemas.api import FolderIn, FolderOut
from app.services import documents as service

router = APIRouter(prefix="/folders", tags=["folders"])


@router.get("", response_model=list[FolderOut])
def list_folders(db: Db):
    return [
        FolderOut(id=folder.id, name=folder.name, document_count=count)
        for folder, count in service.list_folders(db)
    ]


@router.post("", response_model=FolderOut, status_code=201)
def create_folder(body: FolderIn, db: Db):
    return service.save_folder(db, body.name)


@router.patch("/{folder_id}", response_model=FolderOut)
def rename_folder(folder_id: str, body: FolderIn, db: Db):
    return service.save_folder(db, body.name, folder_id)


@router.delete("/{folder_id}", status_code=204)
def delete_folder(folder_id: str, db: Db):
    """Delete a folder. The documents inside are kept."""
    service.delete_folder(db, folder_id)
