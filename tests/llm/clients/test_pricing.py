import pytest

from tidy_desktop.llm.clients.pricing import cost_usd


def test_prices_known_model() -> None:
    assert cost_usd("claude-sonnet-5-5", 1_000_000, 100_000) == pytest.approx(2.00 + 1.00)


def test_unknown_model_has_no_price() -> None:
    assert cost_usd("some-new-model", 100, 100) is None
