"""Word extraction with python-docx."""

from pathlib import Path

import docx
from docx.table import Table

from app.core.config import Settings
from app.core.errors import ExtractionError
from app.services.extraction.base import ExtractedDocument, keep_filled, split_into_sections

EQUATION_TAG = "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"


def extract_docx(path: Path, settings: Settings) -> ExtractedDocument:
    try:
        document = docx.Document(str(path))
    except Exception as error:
        raise ExtractionError("The Word file is damaged and could not be opened.") from error

    blocks: list[tuple[bool, str]] = []
    for item in document.iter_inner_content():  # paragraphs and tables, in reading order
        if isinstance(item, Table):
            blocks.append((False, table_to_text(item)))
        elif item.text.strip():
            style = (item.style.name or "") if item.style else ""
            blocks.append((style in ("Title", "Heading 1", "Heading 2"), item.text))

    equations = sum(1 for _ in document.element.body.iter(EQUATION_TAG))
    warnings = []
    if equations:
        warnings.append(
            f"{equations} Word equation(s) could not be converted to text. "
            "Export the file as PDF to keep more of the maths."
        )
    info = document.core_properties
    metadata = keep_filled(title=info.title, author=info.author, subject=info.subject)
    return ExtractedDocument("section", split_into_sections(blocks), metadata, warnings)


def table_to_text(table) -> str:
    """One line per row, cells separated by ' | ', so columns stay readable."""
    return "\n".join(
        " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells) for row in table.rows
    )
