"""Provider-neutral types shared by every LLM client."""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, field_validator

JPEG_SIGNATURE = b"\xff\xd8\xff"


class Message(BaseModel):
    """A chat message. The system prompt is passed separately."""

    model_config = ConfigDict(frozen=True)

    role: Literal["user", "assistant"]
    content: str
    images: tuple[bytes, ...] = ()  # JPEG files, sent to the model with the text

    @field_validator("images")
    @classmethod
    def images_are_jpeg(cls, images: tuple[bytes, ...]) -> tuple[bytes, ...]:
        """Every client sends images as JPEG, so anything else is rejected here."""
        if any(not image.startswith(JPEG_SIGNATURE) for image in images):
            raise ValueError("images must be JPEG files")
        return images


class LLMResponse(BaseModel):
    """Provider-neutral result of one LLM call."""

    model_config = ConfigDict(frozen=True)

    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    latency_ms: float
    stop_reason: str | None  # raw provider value, e.g. "end_turn" or "stop"
    started_at: float  # timestamp in seconds since the epoch
    finished_at: float  # timestamp in seconds since the epoch


class LLMClient(Protocol):
    """Common interface for LLM providers."""

    # TODO: add complete_structured() returning a Pydantic model (typed JSON output)
    # TODO: add stream() yielding text chunks as they arrive

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse: ...
