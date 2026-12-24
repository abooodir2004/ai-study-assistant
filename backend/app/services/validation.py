"""Decide whether an upload really is what its name claims.

The browser's MIME type and the file extension are both chosen by the sender, so
neither is evidence. We look at the bytes.
"""

import zipfile
from pathlib import Path

from app.core.errors import InvalidFileError

SUPPORTED_TYPES = ("pdf", "docx", "pptx", "txt")

# A .docx/.pptx is a zip. This member tells the two apart from any other zip.
OFFICE_MAIN_PART = {"docx": "word/document.xml", "pptx": "ppt/presentation.xml"}


def file_type_from_name(filename: str) -> str:
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in SUPPORTED_TYPES:
        raise InvalidFileError("Unsupported file type. Use PDF, DOCX, PPTX or TXT.")
    return extension


def validate_content(path: Path, file_type: str, max_uncompressed_mb: int) -> None:
    if path.stat().st_size == 0:
        raise InvalidFileError("The file is empty.")
    if file_type == "pdf":
        with path.open("rb") as f:
            if b"%PDF-" not in f.read(1024):
                raise InvalidFileError("This file is named .pdf but is not a PDF.")
    elif file_type == "txt":
        decode_text(path.read_bytes())
    else:
        _validate_office(path, file_type, max_uncompressed_mb)


def _validate_office(path: Path, file_type: str, max_uncompressed_mb: int) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
    except zipfile.BadZipFile:
        raise InvalidFileError(
            f"This file is not a readable .{file_type}. It may be damaged, password-protected "
            "or renamed from another format."
        ) from None
    if OFFICE_MAIN_PART[file_type] not in {m.filename for m in members}:
        raise InvalidFileError(f"This file is named .{file_type} but has different content.")
    # A zip bomb is a tiny file that expands to gigabytes. Python's zipfile never reads
    # past the declared size, so checking declared sizes is enough.
    if sum(m.file_size for m in members) > max_uncompressed_mb * 1024 * 1024:
        raise InvalidFileError("This file expands to an unsafe size and was refused.")


def decode_text(data: bytes) -> str:
    """Decode a text file, trying the encodings students' files actually use."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ["utf-16"]
    elif b"\x00" in data:
        raise InvalidFileError("This file is named .txt but contains binary data.")
    else:
        encodings = ["utf-8-sig", "cp1252"]
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise InvalidFileError("The text encoding was not recognised. Save the file as UTF-8.")
