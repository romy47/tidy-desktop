"""Reads text from images with Tesseract, locally and for free."""

import pytesseract
from PIL.Image import Image

from tidy_desktop.processing_pipeline.core.types import TextSource
from tidy_desktop.processing_pipeline.engines.ocr.types import OcrEngine


class TesseractOcrEngine(OcrEngine):
    """Needs the tesseract binary on the PATH (brew install tesseract)."""

    name = TextSource.TESSERACT

    def __init__(self, languages: str = "eng") -> None:
        self.languages = languages  # Tesseract's format, e.g. "eng" or "eng+deu"

    def read_text(self, image: Image) -> str:
        text: str = pytesseract.image_to_string(image, lang=self.languages)
        return text.strip()
