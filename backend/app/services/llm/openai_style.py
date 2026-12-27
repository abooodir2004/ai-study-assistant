"""OpenAI, and any other server that copies its chat format (Ollama, LM Studio, ...)."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import openai

from app.core.errors import LlmError
from app.services.llm.base import Completion

logger = logging.getLogger(__name__)


class OpenAiStyleProvider:
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self.name = "compatible" if base_url else "openai"
        self.model = model
        # A base URL is always passed, so the SDK never picks one up from the environment.
        self.client = openai.OpenAI(
            api_key=api_key or "not-needed",
            base_url=base_url or "https://api.openai.com/v1",
            timeout=120,
        )

    def stream(
        self, system: str, messages: list[dict[str, str]], *, quick: bool = False
    ) -> Iterator[str | Completion]:
        # OpenAI renamed this field; many compatible servers only know the old name.
        limit_field = "max_tokens" if self.name == "compatible" else "max_completion_tokens"
        model, usage, finish = self.model, None, None
        with (
            _readable_errors(self.model),
            self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, *messages],
                stream=True,
                stream_options={"include_usage": True},
                **{limit_field: 4000 if quick else 16000},
            ) as stream,
        ):
            for event in stream:
                model, usage = event.model or model, event.usage or usage
                if event.choices:
                    finish = event.choices[0].finish_reason or finish
                    if event.choices[0].delta.content:
                        yield event.choices[0].delta.content
        if finish == "content_filter":
            raise LlmError("The model declined to answer this question.")
        yield Completion(
            model=model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            cut_off=finish == "length",
        )

    def check(self) -> None:
        with _readable_errors(self.model):
            self.client.models.retrieve(self.model)


@contextmanager
def _readable_errors(model: str):
    try:
        yield
    except openai.AuthenticationError as error:
        raise LlmError("The provider did not accept the API key. Check it in .env.") from error
    except openai.PermissionDeniedError as error:
        raise LlmError("This API key is not allowed to do that.") from error
    except openai.NotFoundError as error:
        raise LlmError(f"The provider does not offer the model “{model}”.") from error
    except openai.RateLimitError as error:
        raise LlmError("The provider's rate or spending limit was reached.") from error
    except openai.APIStatusError as error:
        logger.warning("Provider returned %s: %s", error.status_code, error.message)
        raise LlmError(f"The provider returned an error ({error.status_code}).") from error
    except openai.APIConnectionError as error:
        raise LlmError("The provider could not be reached. Is its address right?") from error
    except openai.APIError as error:  # an error sent in the middle of a stream
        logger.warning("Provider error while streaming: %s", error.message)
        raise LlmError("The provider stopped with an error.") from error
