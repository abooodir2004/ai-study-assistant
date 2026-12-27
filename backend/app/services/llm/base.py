"""What every language model provider has in common."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Completion:
    """Facts about a finished response, as reported by the provider."""

    model: str
    input_tokens: int
    output_tokens: int
    cut_off: bool = False  # the answer reached the length limit


class LlmProvider(Protocol):
    """To support a new provider, write a class like this and add it in __init__.py."""

    name: str
    model: str

    def stream(
        self, system: str, messages: list[dict[str, str]], *, quick: bool = False
    ) -> Iterator[str | Completion]:
        """Yield the text in pieces as it is written, then one Completion.

        `quick` is for small helper tasks: less reasoning and a shorter limit.
        Raises LlmError with a message that is safe to show.
        """
        ...

    def check(self) -> None:
        """Ask the provider, without generating text, whether the key and model work."""
        ...
