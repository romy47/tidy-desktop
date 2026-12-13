"""Types shared by the OCR engines."""

from typing import Protocol

from PIL.Image import Image


class OcrEngine(Protocol):
    """Reads the text in an image. Implemented by TesseractOcrEngine, a vision model later."""

    name: str

    def read_text(self, image: Image) -> str:
        """The text in the image, in reading order. Empty when the image holds no text."""
        ...
