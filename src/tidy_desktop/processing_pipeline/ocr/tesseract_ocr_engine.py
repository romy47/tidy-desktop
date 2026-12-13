"""Reads text from images with Tesseract, locally and for free."""

from PIL.Image import Image

from tidy_desktop.processing_pipeline.ocr.types import OcrEngine


class TesseractOcrEngine(OcrEngine):
    """Needs the tesseract binary on the PATH (brew install tesseract)."""

    name = "tesseract"

    def __init__(self, languages: str = "eng") -> None:
        self.languages = languages  # Tesseract's format, e.g. "eng" or "eng+deu"

    def read_text(self, image: Image) -> str:
        raise NotImplementedError
