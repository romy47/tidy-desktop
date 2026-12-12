"""Hooks that see every LLM call, e.g. for logging or tracing."""

import logging
from typing import Protocol
from uuid import UUID, uuid4

from langfuse import Langfuse, LangfuseGeneration

from tidy_desktop.llm.types import LLMClient, LLMResponse, Message

logger = logging.getLogger(__name__)


class LLMObserver(Protocol):
    """Gets called when each LLM call starts and completes."""

    def on_start(self, call_id: UUID, messages: list[Message], system: str | None) -> None: ...

    def on_complete(
        self, call_id: UUID, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None: ...


class LoggingObserver(LLMObserver):
    """Logs tokens, cost and latency of each call."""

    def on_start(self, call_id: UUID, messages: list[Message], system: str | None) -> None:
        logger.info("llm call started call_id=%s", call_id)

    def on_complete(
        self, call_id: UUID, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None:
        cost = "unknown" if response.cost_usd is None else f"${response.cost_usd:.6f}"
        logger.info(
            "llm call call_id=%s provider=%s model=%s input_tokens=%d output_tokens=%d"
            " cost=%s latency_ms=%.0f",
            call_id,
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
    """Wraps any LLMClient and notifies observers when each call starts and completes.

    Used for logging, tracing, or any other side effects that need to observe. We can hold
    multiple observers for each LLM call (e.g. one for logging, one for tracing with langfuse).
    """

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
        call_id = uuid4()
        for observer in self._observers:
            observer.on_start(call_id, messages, system)
        response = await self._client.complete(messages, system=system, max_tokens=max_tokens)
        for observer in self._observers:
            observer.on_complete(call_id, messages, system, response)
        return response


class LangfuseObserver(LLMObserver):
    """Observer that sends LLM call data to Langfuse for tracing."""

    def __init__(self, langfuse: Langfuse) -> None:
        self._langfuse = langfuse
        self._open_generations: dict[UUID, LangfuseGeneration] = {}

    def on_start(self, call_id: UUID, messages: list[Message], system: str | None) -> None:
        chat: list[dict[str, str]] = []
        if system is not None:
            chat.append({"role": "system", "content": system})
        for message in messages:
            chat.append({"role": message.role, "content": message.content})
        generation = self._langfuse.start_observation(
            name="llm_call", as_type="generation", input=chat
        )
        self._open_generations[call_id] = generation

    def on_complete(
        self, call_id: UUID, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None:
        completed_generation = self._open_generations.pop(call_id)
        completed_generation.update(
            model=response.model,
            output=response.text,
            usage_details={"input": response.input_tokens, "output": response.output_tokens},
            cost_details=None if response.cost_usd is None else {"total": response.cost_usd},
            metadata={"provider": response.provider, "stop_reason": response.stop_reason},
        )
        completed_generation.end()
