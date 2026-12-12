import asyncio
import logging
from uuid import UUID, uuid4

import pytest

from tidy_desktop.llm.observers import LLMObserver, LoggingObserver, ObservedLLMClient
from tidy_desktop.llm.types import LLMClient, LLMResponse, Message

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


class StubClient(LLMClient):
    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        return RESPONSE


class RecordingObserver(LLMObserver):
    def __init__(self) -> None:
        self.starts: list[tuple[UUID, list[Message], str | None]] = []
        self.calls: list[tuple[UUID, list[Message], str | None, LLMResponse]] = []

    def on_start(self, call_id: UUID, messages: list[Message], system: str | None) -> None:
        self.starts.append((call_id, messages, system))

    def on_complete(
        self, call_id: UUID, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None:
        self.calls.append((call_id, messages, system, response))


def test_observed_client_notifies_every_observer() -> None:
    first, second = RecordingObserver(), RecordingObserver()
    client = ObservedLLMClient(StubClient(), observers=[first, second])
    messages = [Message(role="user", content="hi")]

    response = asyncio.run(client.complete(messages, system="Be brief."))

    assert response == RESPONSE
    call_id = first.starts[0][0]
    assert first.starts == [(call_id, messages, "Be brief.")]
    assert first.calls == [(call_id, messages, "Be brief.", RESPONSE)]
    assert second.starts == first.starts
    assert second.calls == first.calls


def test_logging_observer_logs_tokens_cost_and_latency(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="tidy_desktop.llm.observers")

    LoggingObserver().on_complete(uuid4(), [], None, RESPONSE)

    record = caplog.records[0]
    assert "input_tokens=12 output_tokens=5 cost=$0.000004 latency_ms=420" in record.getMessage()
    fields = record.__dict__["llm"]
    assert fields["model"] == "claude-haiku-5-5"
    assert "text" not in fields
