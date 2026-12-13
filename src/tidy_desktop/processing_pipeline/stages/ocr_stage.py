"""Reads the text in images and scanned PDFs, so later stages can read what they say."""

import logging
from dataclasses import dataclass

from PIL.Image import Image

from tidy_desktop.processing_pipeline.ocr.types import OcrEngine
from tidy_desktop.processing_pipeline.types import Stage, StageContext

logger = logging.getLogger(__name__)

IMAGE_FILE_TYPES = frozenset({"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"})


@dataclass(frozen=True)
class OcrText:
    """What the stage saves in context.results["ocr"]."""

    text: str  # every page's text, in page order
    page_count: int  # 1 for an image
    engine: str  # the OcrEngine's name, e.g. "tesseract"


class OcrStage(Stage):
    """Runs OCR on images, and on PDFs that extract_text found no text in. Skips everything else.

    Must run after PdfTextStage. A corrupt image or PDF raises, so the queue retries it.
    """

    name = "ocr"

    def __init__(self, engine: OcrEngine, pdf_dpi: int = 300) -> None:
        self.engine = engine
        self.pdf_dpi = pdf_dpi  # resolution scanned PDF pages are rendered at before OCR

    def run(self, context: StageContext) -> None:
        raise NotImplementedError

    def _needs_ocr(self, context: StageContext) -> bool:
        """True for an image, or a PDF whose extract_text result has empty text."""
        raise NotImplementedError

    def _load_pages(self, context: StageContext) -> list[Image]:
        """The image itself, or every page of the PDF rendered at pdf_dpi."""
        raise NotImplementedError
