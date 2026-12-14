"""Types shared by the OCR engines."""

from typing import Protocol

from PIL.Image import Image

from tidy_desktop.processing_pipeline.core.types import TextSource


class OcrEngine(Protocol):
    """Reads the text in an image. Implemented by TesseractOcrEngine, a vision model later."""

    name: TextSource

    def read_text(self, image: Image) -> str:
        """The text in the image, in reading order. Empty when the image holds no text."""
        ...
