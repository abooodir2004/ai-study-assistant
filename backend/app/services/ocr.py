"""Optical character recognition through the free Tesseract program."""

import logging
import shutil
from dataclasses import dataclass

import pymupdf
import pytesseract
from PIL import Image

from app.core.config import Settings

logger = logging.getLogger(__name__)

OCR_DPI = 200
MAX_SIDE_PX = 4000  # a hostile PDF can declare a gigantic page
PAGE_TIMEOUT_SECONDS = 60


@dataclass
class OcrStatus:
    available: bool
    detail: str


def status(settings: Settings) -> OcrStatus:
    if not settings.ocr_enabled:
        return OcrStatus(False, "Turned off by OCR_ENABLED.")
    command = settings.tesseract_cmd or "tesseract"
    if shutil.which(command) is None:
        return OcrStatus(False, "Tesseract is not installed, so scanned pages cannot be read.")
    return OcrStatus(True, f"Tesseract is installed (language: {settings.ocr_language}).")


def read_page(page: pymupdf.Page, settings: Settings) -> str | None:
    """Draw the page as a picture and read it. Returns None if nothing was recognised."""
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    longest = max(page.rect.width, page.rect.height, 1)
    zoom = min(OCR_DPI / 72, MAX_SIDE_PX / longest)
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    try:
        text = pytesseract.image_to_string(
            image, lang=settings.ocr_language, timeout=PAGE_TIMEOUT_SECONDS
        )
    except (pytesseract.TesseractError, RuntimeError, OSError) as error:
        # One unreadable page should not lose the rest of the document.
        logger.warning("OCR failed on page %s: %s", page.number + 1, error)
        return None
    return text if text.strip() else None
