"""Anthropic implementation of LLMClient."""

import base64
import time

from anthropic import AsyncAnthropic, omit
from anthropic.types import (
    AssistantMessageParam,
    Base64ImageSourceParam,
    ImageBlockParam,
    MessageParam,
    TextBlockParam,
    UserMessageParam,
)

from tidy_desktop.llm.clients.pricing import cost_usd
from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message


class AnthropicClient(LLMClient):
    """LLMClient for Claude models, wrapping the official async SDK client."""

    provider = "anthropic"

    def __init__(self, sdk: AsyncAnthropic, model: str) -> None:
        self._sdk = sdk
        self._model = model

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        params = [_to_param(m) for m in messages]
        started_at = time.time()
        start = time.perf_counter()
        response = await self._sdk.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            messages=params,
            system=system if system is not None else omit,
        )
        latency_ms = (time.perf_counter() - start) * 1000

        # skip thinking blocks
        text = "".join(block.text for block in response.content if block.type == "text")

        usage = response.usage
        return LLMResponse(
            text=text,
            provider=self.provider,
            model=response.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=cost_usd(response.model, usage.input_tokens, usage.output_tokens),
            latency_ms=latency_ms,
            stop_reason=response.stop_reason,
            started_at=started_at,
            finished_at=started_at + latency_ms / 1000,
        )


def _to_param(message: Message) -> MessageParam:
    if message.role == "assistant":
        return AssistantMessageParam(role="assistant", content=message.content)
    if not message.images:
        return UserMessageParam(role="user", content=message.content)
    # Claude's docs recommend images before the text that asks about them
    blocks: list[ImageBlockParam | TextBlockParam] = [_image_block(i) for i in message.images]
    blocks.append(TextBlockParam(type="text", text=message.content))
    return UserMessageParam(role="user", content=blocks)


def _image_block(image: bytes) -> ImageBlockParam:
    source = Base64ImageSourceParam(
        type="base64", media_type="image/jpeg", data=base64.b64encode(image).decode()
    )
    return ImageBlockParam(type="image", source=source)
