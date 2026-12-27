"""Checking the citations in an answer.

A language model can write [S9] when only five passages were sent. Every marker is compared
with the passages that were really in the prompt, and invented ones are removed.
"""

import re

MARKER = re.compile(r"([ \t]*)\[\s*S\d+(?:\s*[,;]\s*S?\d+)*\s*\]", re.IGNORECASE)


def check_citations(answer: str, sent: set[int]) -> tuple[str, set[int], int]:
    """Returns the corrected answer, the numbers it cites, and how many were removed."""
    cited: set[int] = set()
    removed = 0

    def fix(match: re.Match) -> str:
        nonlocal removed
        numbers = [int(n) for n in re.findall(r"\d+", match.group())]
        valid = [n for n in numbers if n in sent]
        removed += len(numbers) - len(valid)
        cited.update(valid)
        # [S1, S3] becomes [S1][S3]
        return match.group(1) + "".join(f"[S{n}]" for n in valid) if valid else ""

    return MARKER.sub(fix, answer), cited, removed


def without_markers(answer: str) -> str:
    """For the conversation history: S1 means another passage in every answer."""
    return MARKER.sub("", answer)
