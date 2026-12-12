import asyncio

import pytest
from pydantic import ValidationError

from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message


class EchoClient(LLMClient):
    """Minimal LLMClient for testing the interface."""

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        return LLMResponse(
            text=messages[-1].content,
            provider="echo",
            model="echo-1",
            input_tokens=3,
            output_tokens=2,
            cost_usd=0.0,
            latency_ms=0.0,
            stop_reason="end_turn",
            started_at=0.0,
            finished_at=0.0,
        )


def test_llm_client_subclass_returns_a_response() -> None:
    client: LLMClient = EchoClient()

    response = asyncio.run(client.complete([Message(role="user", content="hi")]))

    assert response.text == "hi"
    assert response.input_tokens + response.output_tokens == 5


def test_message_is_immutable() -> None:
    message = Message(role="user", content="hi")

    with pytest.raises(ValidationError):
        message.content = "changed"


def test_message_rejects_unknown_role() -> None:
    with pytest.raises(ValidationError):
        Message(role="system", content="hi")  # type: ignore[arg-type]
