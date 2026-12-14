"""Ollama implementation of LLMClient."""

import time
from typing import Any

from ollama import AsyncClient

from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message


class OllamaClient(LLMClient):
    """LLMClient for local models served by Ollama."""

    provider = "ollama"

    def __init__(self, sdk: AsyncClient, model: str) -> None:
        self._sdk = sdk
        self._model = model

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        # Ollama has no system param, so it goes in as the first message
        params: list[dict[str, Any]] = (
            [] if system is None else [{"role": "system", "content": system}]
        )
        params += [m.model_dump() for m in messages]
        started_at = time.time()
        start = time.perf_counter()
        response = await self._sdk.chat(
            model=self._model,
            messages=params,
            options={"num_predict": max_tokens},
            think=False,
        )
        latency_ms = (time.perf_counter() - start) * 1000

        return LLMResponse(
            text=response.message.content or "",
            provider=self.provider,
            model=response.model or self._model,
            # missing when Ollama served the prompt from cache
            input_tokens=response.prompt_eval_count or 0,
            output_tokens=response.eval_count or 0,
            cost_usd=0.0,  # runs locally
            latency_ms=latency_ms,
            stop_reason=response.done_reason,
            started_at=started_at,
            finished_at=started_at + latency_ms / 1000,
        )
