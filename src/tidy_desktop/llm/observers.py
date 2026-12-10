"""Hooks that see every LLM call, e.g. for logging or tracing."""

import logging
from typing import Protocol

from tidy_desktop.llm.types import LLMClient, LLMResponse, Message

logger = logging.getLogger(__name__)


class LLMObserver(Protocol):
    """Gets called after each successful LLM call."""

    def on_complete(
        self, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None: ...


class LoggingObserver(LLMObserver):
    """Logs tokens, cost and latency of each call."""

    def on_complete(
        self, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None:
        cost = "unknown" if response.cost_usd is None else f"${response.cost_usd:.6f}"
        logger.info(
            "llm call provider=%s model=%s input_tokens=%d output_tokens=%d"
            " cost=%s latency_ms=%.0f",
            response.provider,
            response.model,
            response.input_tokens,
            response.output_tokens,
            cost,
            response.latency_ms,
            # same fields as structured data, for JSON log handlers
            extra={"llm": response.model_dump(exclude={"text"})},
        )


class ObservedLLMClient(LLMClient):
    """Wraps any LLMClient and notifies observers after each call."""

    def __init__(self, client: LLMClient, observers: list[LLMObserver]) -> None:
        self._client = client
        self._observers = observers

    @property
    def wrapped(self) -> LLMClient:
        return self._client

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        response = await self._client.complete(messages, system=system, max_tokens=max_tokens)
        for observer in self._observers:
            observer.on_complete(messages, system, response)
        return response
