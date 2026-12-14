import asyncio
import io

from PIL import Image

from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message
from tidy_desktop.processing_pipeline.core.types import ImageCaption
from tidy_desktop.processing_pipeline.engines.image_caption.llm_image_caption_engine import (
    SYSTEM_PROMPT,
    LlmImageCaptionEngine,
)
from tidy_desktop.processing_pipeline.engines.image_caption.types import ImageCaptionEngine


class FakeLLMClient(LLMClient):
    """Answers with a fixed caption and keeps every request it was given."""

    def __init__(self, text: str = "  A receipt from a coffee shop.\n") -> None:
        self.text = text
        self.messages: list[Message] = []
        self.system: str | None = None
        self.max_tokens: int | None = None

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        self.messages = messages
        self.system = system
        self.max_tokens = max_tokens
        return LLMResponse(
            text=self.text,
            provider="fake",
            model="fake-vision-1",
            input_tokens=1000,
            output_tokens=10,
            cost_usd=0.0,
            latency_ms=0.0,
            stop_reason="stop",
            started_at=0.0,
            finished_at=0.0,
        )


def sent_image_sizes(client: FakeLLMClient) -> list[tuple[int, int]]:
    sizes = []
    for image_bytes in client.messages[0].images:
        with Image.open(io.BytesIO(image_bytes)) as image:
            assert image.format == "JPEG"
            sizes.append(image.size)
    return sizes


def test_returns_the_model_caption_for_one_image() -> None:
    client = FakeLLMClient()
    engine: ImageCaptionEngine = LlmImageCaptionEngine(client)

    caption = asyncio.run(engine.caption([Image.new("RGB", (400, 300), "white")]))

    assert caption == ImageCaption(
        text="A receipt from a coffee shop.", model="fake-vision-1", page_count=1
    )


def test_sends_one_user_message_with_every_image_and_the_system_prompt() -> None:
    client = FakeLLMClient()
    pages = [Image.new("RGB", (400, 300), "white") for _ in range(3)]

    caption = asyncio.run(LlmImageCaptionEngine(client).caption(pages))

    assert len(client.messages) == 1
    assert client.messages[0].role == "user"
    assert client.messages[0].content
    assert len(client.messages[0].images) == 3
    assert client.system == SYSTEM_PROMPT
    assert caption.page_count == 3


def test_scales_large_images_down_to_max_edge_keeping_the_aspect_ratio() -> None:
    client = FakeLLMClient()
    engine = LlmImageCaptionEngine(client, max_edge=1024)

    asyncio.run(engine.caption([Image.new("RGB", (4032, 3024)), Image.new("RGB", (1000, 3000))]))

    assert sent_image_sizes(client) == [(1024, 768), (341, 1024)]


def test_leaves_small_images_at_their_size() -> None:
    client = FakeLLMClient()

    asyncio.run(LlmImageCaptionEngine(client).caption([Image.new("RGB", (400, 300))]))

    assert sent_image_sizes(client) == [(400, 300)]


def test_sends_grayscale_images_as_jpeg() -> None:
    client = FakeLLMClient()

    asyncio.run(LlmImageCaptionEngine(client).caption([Image.new("L", (40, 30))]))

    assert sent_image_sizes(client) == [(40, 30)]
