import io

from PIL import Image

from tidy_desktop.llm.clients.types import LLMClient, LLMResponse, Message
from tidy_desktop.processing_pipeline.core.types import TextSource
from tidy_desktop.processing_pipeline.engines.ocr.types import OcrEngine
from tidy_desktop.processing_pipeline.engines.ocr.vision_ocr_engine import (
    MAX_TOKENS,
    NO_TEXT,
    SYSTEM_PROMPT,
    USER_PROMPT,
    VisionOcrEngine,
)


class FakeLLMClient(LLMClient):
    """Answers with fixed text and keeps every request it was given."""

    def __init__(self, text: str = "  Receipt\nTotal $4.50\n") -> None:
        self.text = text
        self.calls: list[tuple[list[Message], str | None, int]] = []

    async def complete(
        self,
        messages: list[Message],
        *,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        self.calls.append((messages, system, max_tokens))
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


def sent_image_size(client: FakeLLMClient) -> tuple[int, int]:
    [image_bytes] = client.calls[0][0][0].images
    with Image.open(io.BytesIO(image_bytes)) as image:
        assert image.format == "JPEG"
        return image.size


def test_is_an_ocr_engine_named_vision_model() -> None:
    engine: OcrEngine = VisionOcrEngine(FakeLLMClient())
    assert engine.name == TextSource.VISION_MODEL


def test_returns_the_model_text_without_outer_whitespace() -> None:
    engine = VisionOcrEngine(FakeLLMClient())
    assert engine.read_text(Image.new("RGB", (200, 100), "white")) == "Receipt\nTotal $4.50"


def test_returns_empty_text_when_the_model_finds_none() -> None:
    engine = VisionOcrEngine(FakeLLMClient(f" {NO_TEXT}\n"))
    assert engine.read_text(Image.new("RGB", (200, 100), "white")) == ""


def test_sends_one_image_with_the_transcribe_prompts() -> None:
    client = FakeLLMClient()
    VisionOcrEngine(client).read_text(Image.new("RGB", (200, 100), "white"))
    [(messages, system, max_tokens)] = client.calls
    [message] = messages
    assert message.role == "user"
    assert message.content == USER_PROMPT
    assert len(message.images) == 1
    assert system == SYSTEM_PROMPT
    assert max_tokens == MAX_TOKENS


def test_scales_large_images_down_to_max_edge() -> None:
    client = FakeLLMClient()
    VisionOcrEngine(client, max_edge=800).read_text(Image.new("RGB", (2400, 1200), "white"))
    assert sent_image_size(client) == (800, 400)


def test_keeps_small_images_at_their_size() -> None:
    client = FakeLLMClient()
    VisionOcrEngine(client).read_text(Image.new("RGB", (600, 300), "white"))
    assert sent_image_size(client) == (600, 300)


def test_sends_rgba_and_grayscale_images_as_jpeg() -> None:
    client = FakeLLMClient()
    engine = VisionOcrEngine(client)
    engine.read_text(Image.new("RGBA", (100, 100)))
    engine.read_text(Image.new("L", (100, 100)))
    assert len(client.calls) == 2
