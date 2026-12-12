import logging
from uuid import uuid4

import pytest

from tidy_desktop.llm.clients.types import LLMResponse
from tidy_desktop.llm.observers.logging_observer import LoggingObserver

RESPONSE = LLMResponse(
    text="hi",
    provider="anthropic",
    model="claude-haiku-5-5",
    input_tokens=12,
    output_tokens=5,
    cost_usd=0.0000037,
    latency_ms=420.0,
    stop_reason="end_turn",
    started_at=0.0,
    finished_at=0.42,
)


def test_logging_observer_logs_tokens_cost_and_latency(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="tidy_desktop.llm.observers.logging_observer")

    LoggingObserver().on_complete(uuid4(), [], None, RESPONSE)

    record = caplog.records[0]
    assert "input_tokens=12 output_tokens=5 cost=$0.000004 latency_ms=420" in record.getMessage()
    fields = record.__dict__["llm"]
    assert fields["model"] == "claude-haiku-5-5"
    assert "text" not in fields
