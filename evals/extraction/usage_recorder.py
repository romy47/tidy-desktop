"""Adds up the tokens and cost of model calls, so each result can show its own."""

from uuid import UUID

from evals.extraction.types import Usage
from tidy_desktop.llm.clients.types import LLMResponse, Message
from tidy_desktop.llm.observers.types import LLMObserver


class UsageRecorder(LLMObserver):
    """Counts every call it observes until take() hands the total over and starts again."""

    def __init__(self) -> None:
        self._usage = Usage()

    def on_start(self, call_id: UUID, messages: list[Message], system: str | None) -> None:
        pass

    def on_complete(
        self, call_id: UUID, messages: list[Message], system: str | None, response: LLMResponse
    ) -> None:
        so_far = self._usage
        cost = None
        if so_far.cost_usd is not None and response.cost_usd is not None:
            cost = so_far.cost_usd + response.cost_usd
        self._usage = Usage(
            calls=so_far.calls + 1,
            input_tokens=so_far.input_tokens + response.input_tokens,
            output_tokens=so_far.output_tokens + response.output_tokens,
            cost_usd=cost,
        )

    def take(self) -> Usage:
        """Usage since the last take(), and reset to zero."""
        usage, self._usage = self._usage, Usage()
        return usage
