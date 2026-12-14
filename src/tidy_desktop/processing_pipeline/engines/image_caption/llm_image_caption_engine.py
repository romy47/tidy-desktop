"""Captions images with a vision model, local through Ollama or Claude."""

from PIL.Image import Image

from tidy_desktop.llm.clients.types import LLMClient, Message
from tidy_desktop.processing_pipeline.core.types import ImageCaption
from tidy_desktop.processing_pipeline.core.utils.to_jpeg import to_jpeg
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
            images=tuple(to_jpeg(image, self.max_edge, self.jpeg_quality) for image in images),
        )
        response = await self.client.complete(
            [message], system=SYSTEM_PROMPT, max_tokens=MAX_TOKENS
        )
        return ImageCaption(
            text=response.text.strip(), model=response.model, page_count=len(images)
        )
