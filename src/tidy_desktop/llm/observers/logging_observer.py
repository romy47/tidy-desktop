"""Observer that logs each LLM call."""

import logging
from uuid import UUID

from tidy_desktop.llm.clients.types import LLMResponse, Message
from tidy_desktop.llm.observers.types import LLMObserver

logger = logging.getLogger(__name__)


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
