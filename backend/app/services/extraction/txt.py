"""Plain text extraction."""

import re
from pathlib import Path

from app.core.config import Settings
from app.services.extraction.base import ExtractedDocument, split_into_sections
from app.services.validation import decode_text

MARKDOWN_HEADING = re.compile(r"#{1,2} \S.*")


def extract_txt(path: Path, settings: Settings) -> ExtractedDocument:
    text = decode_text(path.read_bytes()).replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    blocks = [(bool(MARKDOWN_HEADING.match(p)), p) for p in paragraphs]
    sections = split_into_sections(blocks)
    for section in sections:
        if section.title:
            section.title = section.title.split("\n")[0].lstrip("# ").strip()
    return ExtractedDocument("section", sections)
