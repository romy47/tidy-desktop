"""Captions images with a vision model, local through Ollama or Claude."""

import io

from PIL.Image import Image

from tidy_desktop.llm.clients.types import LLMClient, Message
from tidy_desktop.processing_pipeline.core.types import ImageCaption
from tidy_desktop.processing_pipeline.engines.image_caption.types import ImageCaptionEngine

SYSTEM_PROMPT = (
    "You describe files from someone's Downloads folder so they can be sorted. "
    "Be factual and specific. Name the kind of document or photo when it is clear, "
    "such as a receipt, boarding pass, screenshot or holiday photo. "
    "Never guess who a person is."
)
USER_PROMPT = "Describe what this shows in one or two sentences."
MAX_TOKENS = 200


class LlmImageCaptionEngine(ImageCaptionEngine):
    """Sends the images to an LLMClient as JPEGs, scaled down so their long edge fits max_edge."""

    def __init__(self, client: LLMClient, max_edge: int = 1024, jpeg_quality: int = 85) -> None:
        self.client = client
        self.max_edge = max_edge  # pixels; larger images cost more tokens without a better caption
        self.jpeg_quality = jpeg_quality

    async def caption(self, images: list[Image]) -> ImageCaption:
        message = Message(
            role="user",
            content=USER_PROMPT,
            images=tuple(self._to_jpeg(image) for image in images),
        )
        response = await self.client.complete(
            [message], system=SYSTEM_PROMPT, max_tokens=MAX_TOKENS
        )
        return ImageCaption(
            text=response.text.strip(), model=response.model, page_count=len(images)
        )

    def _to_jpeg(self, image: Image) -> bytes:
        """A JPEG of the image, no larger than max_edge on its long side."""
        resized = image.copy()
        resized.thumbnail((self.max_edge, self.max_edge))
        buffer = io.BytesIO()
        resized.convert("RGB").save(buffer, format="JPEG", quality=self.jpeg_quality)
        return buffer.getvalue()
