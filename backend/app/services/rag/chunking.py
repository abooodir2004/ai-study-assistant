"""Splitting a page into chunks: passages short enough to embed and to search.

Sizes are counted in tokens, the word pieces a model reads. A chunk never crosses a page
border, so every chunk has exactly one page number to cite.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.services.preferences import ChunkingPreferences

TokenSpans = Callable[[str], list[tuple[int, int]]]

# After . ! ? (or Arabic ؟) and a space, or at a blank line.
SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+|\n\s*\n")


@dataclass(frozen=True)
class TextChunk:
    text: str
    page_number: int
    token_count: int


def chunk_pages(
    pages: list[tuple[int, str]], options: ChunkingPreferences, token_spans: TokenSpans
) -> list[TextChunk]:
    """`pages` holds (page number, text)."""
    split = {"sentence": _by_sentence, "fixed": _fixed}[options.strategy]
    size, overlap = options.chunk_size, options.chunk_overlap
    return [
        TextChunk(text[start:end], number, tokens)
        for number, text in pages
        for start, end, tokens in split(text, size, overlap, token_spans)
    ]


def _fixed(text: str, size: int, overlap: int, token_spans: TokenSpans):
    """Every `size` tokens, wherever that falls. Simple, but cuts sentences in half."""
    spans = token_spans(text)
    start = 0
    while start < len(spans):
        window = spans[start : start + size]
        yield window[0][0], window[-1][1], len(window)
        if start + size >= len(spans):
            break
        start += size - overlap


def _by_sentence(text: str, size: int, overlap: int, token_spans: TokenSpans):
    """Fill each chunk with whole sentences. The next one repeats the last few of them."""
    group: list[tuple[int, int, int]] = []  # (start, end, tokens) of each sentence

    def total(sentences) -> int:
        return sum(tokens for _, _, tokens in sentences)

    for sentence in _sentences(text, size, token_spans):
        if group and total(group) + sentence[2] > size:
            yield group[0][0], group[-1][1], total(group)
            while group and (total(group) > overlap or total(group) + sentence[2] > size):
                group.pop(0)
        group.append(sentence)
    if group:
        yield group[0][0], group[-1][1], total(group)


def _sentences(text: str, size: int, token_spans: TokenSpans):
    start = 0
    for end, next_start in [
        *((m.start(), m.end()) for m in SENTENCE_END.finditer(text)),
        (len(text), len(text)),
    ]:
        # A "sentence" longer than a whole chunk (a table, code) is cut by tokens instead.
        for piece_start, piece_end, tokens in _fixed(text[start:end], size, 0, token_spans):
            yield start + piece_start, start + piece_end, tokens
        start = next_start
