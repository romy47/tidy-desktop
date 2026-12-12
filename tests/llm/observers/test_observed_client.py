import asyncio
from uuid import UUID

from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message
from tidy_desktop.llm.observers.observed_client import ObservedLLMClient
from tidy_desktop.llm.observers.types import LLMObserver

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
