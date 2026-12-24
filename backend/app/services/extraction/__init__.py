"""Text extraction. `extract()` picks the right parser for a file type."""

from collections.abc import Callable
from pathlib import Path

from app.core.config import Settings
from app.services.extraction.base import ExtractedDocument, ExtractedPage
from app.services.extraction.docx import extract_docx
from app.services.extraction.pdf import extract_pdf
from app.services.extraction.pptx import extract_pptx
from app.services.extraction.txt import extract_txt

# To support a new format, write one function and add one line here.
EXTRACTORS: dict[str, Callable[[Path, Settings], ExtractedDocument]] = {
    "pdf": extract_pdf,
    "docx": extract_docx,
    "pptx": extract_pptx,
    "txt": extract_txt,
}


def extract(path: Path, file_type: str, settings: Settings) -> ExtractedDocument:
    return EXTRACTORS[file_type](path, settings)


__all__ = ["ExtractedDocument", "ExtractedPage", "extract"]
