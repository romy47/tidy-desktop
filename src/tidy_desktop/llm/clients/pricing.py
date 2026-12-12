"""Per-model token prices, used to put a dollar cost on each call."""

# USD per 1M tokens.
# Source: https://platform.claude.com/docs/en/about-claude/pricing
# TODO: Haiku 5.5 charges $0.50 / $2.50 for prompts over 100K tokens
MODEL_PRICES: dict[str, dict[str, float]] = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00},
    "claude-opus-5-5": {"input": 4.00, "output": 20.00},
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Cost of one call, or None if the model isn't in MODEL_PRICES."""
    price = MODEL_PRICES.get(model)
    if price is None:
        return None
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000
