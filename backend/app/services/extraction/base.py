"""The common result every parser returns, plus helpers they share."""

from dataclasses import dataclass, field

SECTION_TARGET_CHARS = 3000


@dataclass
class ExtractedPage:
    text: str
    title: str | None = None
    used_ocr: bool = False


@dataclass
class ExtractedDocument:
    unit: str  # page | slide | section
    pages: list[ExtractedPage]
    metadata: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def keep_filled(**values: object) -> dict[str, str]:
    """Metadata as strings, without the fields the author left empty."""
    return {k: str(v).strip()[:300] for k, v in values.items() if v and str(v).strip()}


def split_into_sections(blocks: list[tuple[bool, str]]) -> list[ExtractedPage]:
    """Group (is_heading, text) blocks into sections.

    DOCX and TXT files store no page numbers: Word decides them while drawing. So we
    cite sections instead of inventing page numbers. A section starts at a heading, or
    when the current one passes SECTION_TARGET_CHARS.
    """
    sections: list[ExtractedPage] = []
    current: list[str] = []
    title: str | None = None
    size = 0

    def close() -> None:
        nonlocal current, size
        if any(text.strip() for text in current):
            sections.append(ExtractedPage(text="\n\n".join(current), title=title))
        current, size = [], 0

    for is_heading, text in blocks:
        if is_heading:
            close()
            title = text.strip()[:200] or None
        elif size and size + len(text) > SECTION_TARGET_CHARS:
            close()
        current.append(text)
        size += len(text)
    close()
    return sections
