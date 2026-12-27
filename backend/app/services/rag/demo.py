"""The answer in demo mode: no language model, only sentences copied from the passages.

Retrieval is real. Instead of writing an answer, this picks the sentences whose vectors are
closest to the question. It shows clearly what the LLM adds: explaining, not finding.
"""

import re

import numpy as np

from app.services.rag.embeddings import Embedder
from app.services.rag.retrieval import Passage

SENTENCE_BREAK = re.compile(r"(?<=[.!?؟])\s+|\n\s*\n")
MAX_SENTENCES = 4


def demo_answer(embedder: Embedder, vector: np.ndarray, passages: list[tuple[int, Passage]]) -> str:
    sentences = [
        (number, " ".join(sentence.split()))
        for number, passage in passages
        for sentence in SENTENCE_BREAK.split(passage.text)
        if len(sentence.split()) >= 4 and not sentence.endswith("?")
    ] or [(number, " ".join(passage.text.split())) for number, passage in passages]
    first_seen = {text: i for i, (_, text) in reversed(list(enumerate(sentences)))}
    unique = [sentences[i] for i in sorted(first_seen.values())]

    scores = embedder.embed([text for _, text in unique]) @ vector
    best = sorted(np.argsort(-scores)[:MAX_SENTENCES])  # keep the reading order
    return "\n\n".join(f"> {_plain(unique[i][1])} [S{unique[i][0]}]" for i in best)


def _plain(text: str) -> str:
    """Document text is not Markdown, so its symbols must not format the answer."""
    return re.sub(r"([\\`*_{}\[\]<>#|$~])", r"\\\1", text)
