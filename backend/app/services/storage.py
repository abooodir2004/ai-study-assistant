"""Where original files live on disk.

Files are named by our own random id, never by the user's filename. That makes path
traversal ("../../secrets") impossible: no user input ever becomes part of a path.
"""

import hashlib
import os
import uuid
from pathlib import Path
from typing import BinaryIO

from app.core.config import Settings
from app.core.errors import InvalidFileError

CHUNK_BYTES = 1024 * 1024


class FileStorage:
    def __init__(self, settings: Settings):
        self.root = settings.upload_dir
        self.max_bytes = settings.max_upload_mb * 1024 * 1024
        self.max_mb = settings.max_upload_mb
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, document_id: str, file_type: str) -> Path:
        return self.root / f"{document_id}.{file_type}"

    def save_temporary(self, source: BinaryIO) -> tuple[Path, str, int]:
        """Copy an upload to disk in small pieces. Returns path, SHA-256 and size."""
        temporary = self.root / f"{uuid.uuid4()}.part"
        digest, size = hashlib.sha256(), 0
        try:
            with temporary.open("wb") as target:
                while piece := source.read(CHUNK_BYTES):
                    size += len(piece)
                    if size > self.max_bytes:
                        raise InvalidFileError(f"The file is larger than {self.max_mb} MB.")
                    digest.update(piece)
                    target.write(piece)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        return temporary, digest.hexdigest(), size

    def keep(self, temporary: Path, document_id: str, file_type: str) -> None:
        os.replace(temporary, self.path(document_id, file_type))

    def delete(self, document_id: str, file_type: str) -> None:
        self.path(document_id, file_type).unlink(missing_ok=True)
