"""PDF extraction with PyMuPDF, falling back to OCR for scanned pages."""

import logging
from pathlib import Path

import pymupdf

from app.core.config import Settings
from app.core.errors import ExtractionError
from app.services import ocr
from app.services.extraction.base import ExtractedDocument, ExtractedPage, keep_filled

logger = logging.getLogger(__name__)

MIN_TEXT_CHARS = 20  # fewer than this on a page containing an image suggests a scan


def extract_pdf(path: Path, settings: Settings) -> ExtractedDocument:
    try:
        document = pymupdf.open(path, filetype="pdf")
    except Exception as error:
        raise ExtractionError("The PDF is damaged and could not be opened.") from error

    with document:
        if document.needs_pass:
            raise ExtractionError("The PDF is password-protected. Upload an unlocked copy.")
        if document.page_count > settings.max_pages_per_document:
            raise ExtractionError(
                f"The PDF has {document.page_count} pages. "
                f"The limit is {settings.max_pages_per_document}."
            )
        ocr_ready = ocr.status(settings).available
        pages, unread_scans = [], []
        for number, page in enumerate(document, start=1):
            text = page.get_text("text")
            used_ocr = False
            if len(text.strip()) < MIN_TEXT_CHARS and page.get_images():
                ocr_text = ocr.read_page(page, settings) if ocr_ready else None
                if ocr_text:
                    text, used_ocr = ocr_text, True
                else:
                    unread_scans.append(number)
            pages.append(ExtractedPage(text=text, used_ocr=used_ocr))

        info = document.metadata or {}
        metadata = keep_filled(
            title=info.get("title"), author=info.get("author"), subject=info.get("subject")
        )

    warnings = []
    if unread_scans:
        shown = ", ".join(map(str, unread_scans[:10])) + ("…" if len(unread_scans) > 10 else "")
        reason = "OCR found no text on them" if ocr_ready else "OCR is not available"
        warnings.append(f"Pages with images but no readable text ({reason}): {shown}.")
    return ExtractedDocument("page", pages, metadata, warnings)
