"""Observer that traces each LLM call to Langfuse."""

from uuid import UUID

from langfuse import Langfuse, LangfuseGeneration

from tidy_desktop.llm.clients.types import LLMResponse, Message
from tidy_desktop.llm.observers.types import LLMObserver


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
