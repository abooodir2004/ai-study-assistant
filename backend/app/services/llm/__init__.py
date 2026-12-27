"""Language models. `choose_provider()` returns the one selected on the Settings page."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.services import preferences
from app.services.llm.base import Completion, LlmProvider
from app.services.llm.catalog import CLAUDE_MODELS, DEFAULT_CLAUDE_MODEL
from app.services.llm.claude import ClaudeProvider
from app.services.llm.openai_style import OpenAiStyleProvider
from app.services.preferences import LlmPreferences


@dataclass(frozen=True)
class Choice:
    preferences: LlmPreferences
    provider: LlmProvider | None  # None = demo mode, no language model
    problem: str | None = None  # why the selected provider cannot be used


def choose_provider(db: Session, settings: Settings) -> Choice:
    chosen = preferences.load(db, LlmPreferences)
    if chosen is None:
        # Nothing selected yet: use Claude as soon as there is a key, otherwise the demo.
        has_key = bool(settings.anthropic_api_key.get_secret_value())
        chosen = LlmPreferences(
            provider="anthropic" if has_key else "demo",
            model=DEFAULT_CLAUDE_MODEL if has_key else "",
        )
    problem = problem_with(chosen, settings)
    return Choice(chosen, None if problem else _build(chosen, settings), problem)


def problem_with(chosen: LlmPreferences, settings: Settings) -> str | None:
    if chosen.provider == "demo":
        return None
    if chosen.provider == "anthropic":
        if not settings.anthropic_api_key.get_secret_value():
            return "ANTHROPIC_API_KEY is not set in backend/.env."
        if chosen.model not in CLAUDE_MODELS:
            return "Choose one of the listed Claude models."
    elif chosen.provider == "openai" and not settings.openai_api_key.get_secret_value():
        return "OPENAI_API_KEY is not set in backend/.env."
    elif chosen.provider == "compatible" and not settings.compatible_base_url:
        return "COMPATIBLE_BASE_URL is not set in backend/.env."
    return None if chosen.model.strip() else "Enter the name of the model to use."


def _build(chosen: LlmPreferences, settings: Settings) -> LlmProvider | None:
    model = chosen.model.strip()
    if chosen.provider == "anthropic":
        return ClaudeProvider(settings.anthropic_api_key.get_secret_value(), model)
    if chosen.provider == "openai":
        return OpenAiStyleProvider(settings.openai_api_key.get_secret_value(), model)
    if chosen.provider == "compatible":
        key = settings.compatible_api_key.get_secret_value()
        return OpenAiStyleProvider(key, model, settings.compatible_base_url)
    return None


__all__ = ["Choice", "Completion", "LlmProvider", "choose_provider", "problem_with"]
