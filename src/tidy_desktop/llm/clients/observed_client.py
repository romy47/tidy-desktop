"""LLMClient wrapper that tells observers about every call."""

from uuid import uuid4

from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message
from tidy_desktop.llm.observers.types import LLMObserver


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
