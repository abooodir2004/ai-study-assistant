"""Claude models offered on the Settings page, and prices for the cost estimate.

US dollars per million tokens, checked on 2026-12-10 at https://platform.claude.com/docs.
Prices change: an estimate here is not an invoice.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ClaudeModel:
    id: str
    label: str
    input_price: float
    output_price: float
    # Another Claude model takes over inside the same request if this one declines.
    has_fallback: bool


CLAUDE_MODELS = {
    m.id: m
    for m in (
        ClaudeModel("claude-opus-5-6", "Claude Opus 5.6, most capable", 4.00, 20.00, True),
        ClaudeModel("claude-sonnet-5-6", "Claude Sonnet 5.6, balanced", 2.00, 10.00, True),
        ClaudeModel("claude-haiku-5-5", "Claude Haiku 5.5, cheapest", 0.10, 0.50, False),
    )
}
DEFAULT_CLAUDE_MODEL = "claude-opus-5-6"


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """None when we do not know the price, which is different from free."""
    price = CLAUDE_MODELS.get(model)
    if price is None:
        return None
    return (input_tokens * price.input_price + output_tokens * price.output_price) / 1_000_000
