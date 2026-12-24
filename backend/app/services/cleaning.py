"""Turn raw parser output into text worth embedding.

Pure functions: text in, text out. That makes this the easiest part to unit-test.
"""

import math
import re
import unicodedata
from collections import Counter

LIGATURES = str.maketrans(
    {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "\u00a0": " ", "\u00ad": None}
)
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\u2060\ufeff]")
BROKEN_WORD = re.compile(r"([a-z])-\n([a-z])")
PAGE_NUMBER = re.compile(r"(?:page\s+)?\d{1,4}(?:\s*(?:/|of)\s*\d{1,4})?", re.IGNORECASE)

MIN_PAGES_FOR_RUNNING_LINES = 4
RUNNING_LINE_SHARE = 0.6


def clean_text(text: str) -> str:
    # NFC, not NFKC: NFKC would turn x² into x2 and silently break formulas.
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = CONTROL_CHARS.sub("", text.translate(LIGATURES))
    text = BROKEN_WORD.sub(r"\1\2", text)  # "learn-\ning" -> "learning"
    # Collapse spaces inside a line but keep indentation, which matters for code.
    lines = [re.sub(r"(?<=\S)[ \t]+", " ", line).rstrip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")


def clean_pages(pages: list[str], remove_running_lines: bool) -> tuple[list[str], int]:
    """Clean every page. Returns the pages and how many header/footer lines were removed.

    A running header repeated on 300 pages would otherwise appear in every chunk and
    make unrelated chunks look similar to each other.
    """
    if not remove_running_lines or len(pages) < MIN_PAGES_FOR_RUNNING_LINES:
        return [clean_text(p) for p in pages], 0

    split = [p.replace("\r\n", "\n").split("\n") for p in pages]
    tops, bottoms = Counter(), Counter()
    for lines in split:
        filled = [line for line in lines if line.strip()]
        if len(filled) > 2:
            tops[_signature(filled[0])] += 1
            bottoms[_signature(filled[-1])] += 1

    needed = math.ceil(len(pages) * RUNNING_LINE_SHARE)
    removed = 0
    result = []
    for lines in split:
        filled = [i for i, line in enumerate(lines) if line.strip()]
        drop = set()
        if len(filled) > 2:
            first, last = filled[0], filled[-1]
            if tops[_signature(lines[first])] >= needed:
                drop.add(first)
            if bottoms[_signature(lines[last])] >= needed:
                drop.add(last)
        removed += len(drop)
        result.append(clean_text("\n".join(x for i, x in enumerate(lines) if i not in drop)))
    return result, removed


def _signature(line: str) -> str:
    """Make 'Page 3 of 90' and 'Page 4 of 90' count as the same line.

    Only page-number-like text is generalised, so 'Chapter 1' and 'Chapter 2' stay different.
    """
    line = line.strip()
    if PAGE_NUMBER.fullmatch(line):
        return "<page number>"
    return re.sub(r"^\d{1,4}\s+|\s+\d{1,4}$", " ", line).strip().lower() if len(line) > 15 else line


def count_words(text: str) -> int:
    return len(text.split())
