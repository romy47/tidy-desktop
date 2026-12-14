"""Reads the text in images and scanned PDFs, so later stages can read what they say."""

import logging

from tidy_desktop.processing_pipeline.core.types import ExtractedText, Stage, StageContext
from tidy_desktop.processing_pipeline.core.utils.load_page_images import load_page_images
from tidy_desktop.processing_pipeline.engines.ocr.types import OcrEngine

logger = logging.getLogger(__name__)


class OcrStage(Stage):
    """Runs OCR on images, and on PDFs that extract_text found no text in. Skips everything else.

    Must run after PdfTextStage. A corrupt image or PDF raises, so the queue retries it.
    """

    name = "ocr"

    def __init__(self, engine: OcrEngine, pdf_dpi: int = 300) -> None:
        self.engine = engine
        self.pdf_dpi = pdf_dpi  # resolution scanned PDF pages are rendered at before OCR

    def run(self, context: StageContext) -> None:
        if not context.is_image_or_scanned_pdf:
            return

        pages = load_page_images(context.path, context.job.file_type, self.pdf_dpi)
        page_texts = [self.engine.read_text(page) for page in pages]
        text = "\n\n".join(page_text for page_text in page_texts if page_text)

        logger.info("read %d characters from %s with %s", len(text), context.path, self.engine.name)
        context.ocr_text = ExtractedText(text=text, page_count=len(pages), source=self.engine.name)
