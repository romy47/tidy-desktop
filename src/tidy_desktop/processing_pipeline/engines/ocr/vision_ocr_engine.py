"""Reads text from images with a vision model, local through Ollama or Claude.

Only the extraction eval uses it for now: the pipeline keeps TesseractOcrEngine.
"""

from PIL.Image import Image

from tidy_desktop.llm.clients.types import LLMClient, Message
from tidy_desktop.processing_pipeline.core.types import TextSource
from tidy_desktop.processing_pipeline.core.utils.run_sync import run_sync
from tidy_desktop.processing_pipeline.core.utils.to_jpeg import to_jpeg
from tidy_desktop.processing_pipeline.engines.ocr.types import OcrEngine

NO_TEXT = "NO_TEXT"  # what the model answers for an image without text
SYSTEM_PROMPT = (
    "You transcribe the text in images of documents and screens. "
    "Copy every word, number and symbol exactly as shown, in reading order, "
    "one line of output for each line of text. "
    "Never describe the image, summarize, translate, correct or add anything. "
    f"If the image holds no text, answer {NO_TEXT}."
)
USER_PROMPT = "Transcribe all the text in this image."
MAX_TOKENS = 2048


class VisionOcrEngine(OcrEngine):
    """Sends each image to an LLMClient as a JPEG, scaled down so its long edge fits max_edge."""

    name = TextSource.VISION_MODEL

    def __init__(self, client: LLMClient, max_edge: int = 1600, jpeg_quality: int = 90) -> None:
        self.client = client
        self.max_edge = max_edge  # pixels; larger than for captions, so small print stays readable
        self.jpeg_quality = jpeg_quality

    def read_text(self, image: Image) -> str:
        # TODO: make OcrEngine async with the async pipeline, then await the client here
        # instead of blocking on run_sync.
        message = Message(
            role="user",
            content=USER_PROMPT,
            images=(to_jpeg(image, self.max_edge, self.jpeg_quality),),
        )
        response = run_sync(
            self.client.complete([message], system=SYSTEM_PROMPT, max_tokens=MAX_TOKENS)
        )
        text = response.text.strip()
        return "" if text == NO_TEXT else text
