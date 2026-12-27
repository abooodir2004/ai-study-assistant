"""Anthropic Claude, through the official SDK."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import anthropic

from app.core.errors import LlmError
from app.services.llm.base import Completion
from app.services.llm.catalog import CLAUDE_MODELS

logger = logging.getLogger(__name__)


class ClaudeProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str):
        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key, timeout=120)

    def stream(
        self, system: str, messages: list[dict[str, str]], *, quick: bool = False
    ) -> Iterator[str | Completion]:
        extra = {}
        if CLAUDE_MODELS[self.model].has_fallback:
            extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        with (
            _readable_errors(self.model),
            self.client.beta.messages.stream(
                model=self.model,
                system=system,
                messages=messages,
                # The limit includes the model's hidden reasoning, so it is generous.
                max_tokens=4000 if quick else 16000,
                output_config={"effort": "low" if quick else "medium"},
                **extra,
            ) as stream,
        ):
            yield from stream.text_stream
            final = stream.get_final_message()
        if final.stop_reason == "refusal":
            raise LlmError("The model declined to answer this question.")
        yield Completion(
            model=final.model,
            input_tokens=final.usage.input_tokens,
            output_tokens=final.usage.output_tokens,
            cut_off=final.stop_reason == "max_tokens",
        )

    def check(self) -> None:
        with _readable_errors(self.model):
            self.client.models.retrieve(self.model)


@contextmanager
def _readable_errors(model: str):
    """Most specific first. The SDK has already retried what is worth retrying."""
    try:
        yield
    except anthropic.AuthenticationError as error:
        raise LlmError("Claude did not accept ANTHROPIC_API_KEY. Check it in .env.") from error
    except anthropic.PermissionDeniedError as error:
        raise LlmError("This Anthropic key is not allowed to do that.") from error
    except anthropic.NotFoundError as error:
        raise LlmError(f"This Anthropic account cannot use the model {model}.") from error
    except anthropic.RateLimitError as error:
        raise LlmError("Claude's rate or spending limit was reached. Try again later.") from error
    except anthropic.APIStatusError as error:
        logger.warning("Claude returned %s: %s", error.status_code, error.message)
        if error.status_code == 402:
            raise LlmError("The Anthropic account has a billing problem.") from error
        raise LlmError(f"Claude returned an error ({error.status_code}).") from error
    except anthropic.APIConnectionError as error:
        raise LlmError("Claude could not be reached. Check the internet connection.") from error
