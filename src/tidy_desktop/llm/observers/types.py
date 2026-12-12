"""Interface every LLM observer implements."""

from typing import Protocol
from uuid import UUID

from tidy_desktop.llm.clients.types import LLMResponse, Message


class LLMObserver(Protocol):
    """Gets called when each LLM call starts and completes."""

    def on_start(self, call_id: UUID, messages: list[Message], system: str | None) -> None: ...

    def on_complete(
        self, call_id: UUID, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None: ...
