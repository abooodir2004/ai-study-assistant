"""PowerPoint extraction with python-pptx. One slide becomes one page."""

from collections.abc import Iterable, Iterator
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.core.config import Settings
from app.core.errors import ExtractionError
from app.services.extraction.base import ExtractedDocument, ExtractedPage, keep_filled
from app.services.extraction.docx import table_to_text


def extract_pptx(path: Path, settings: Settings) -> ExtractedDocument:
    try:
        presentation = Presentation(str(path))
    except Exception as error:
        raise ExtractionError("The PowerPoint file is damaged and could not be opened.") from error

    pages = []
    for slide in presentation.slides:
        parts = [text for text in _shape_texts(slide.shapes) if text.strip()]
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"Speaker notes: {notes}")
        title_shape = slide.shapes.title
        title = title_shape.text_frame.text.strip()[:200] if title_shape is not None else None
        pages.append(ExtractedPage(text="\n\n".join(parts), title=title or None))

    info = presentation.core_properties
    metadata = keep_filled(title=info.title, author=info.author, subject=info.subject)
    return ExtractedDocument("slide", pages, metadata)


def _shape_texts(shapes: Iterable) -> Iterator[str]:
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _shape_texts(shape.shapes)
        elif shape.has_text_frame:
            yield shape.text_frame.text.replace("\v", "\n")
        elif getattr(shape, "has_table", False):
            yield table_to_text(shape.table)
