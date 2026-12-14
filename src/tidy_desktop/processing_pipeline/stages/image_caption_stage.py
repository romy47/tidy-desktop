"""Describes what images and scanned PDFs show, so later stages can sort photos and scans."""

import logging

from tidy_desktop.processing_pipeline.core.types import Stage, StageContext
from tidy_desktop.processing_pipeline.core.utils.load_page_images import load_page_images
from tidy_desktop.processing_pipeline.core.utils.run_sync import run_sync
from tidy_desktop.processing_pipeline.engines.image_caption.types import (
    ImageCaptionEngine,
    ImageCaptionPdfPages,
)

logger = logging.getLogger(__name__)


class ImageCaptionStage(Stage):
    """Captions images, and PDFs that extract_text found no text in. Skips everything else.

    Must run after PdfTextStage. A corrupt image or PDF raises, so the queue retries it.
    """

    name = "image_caption"

    def __init__(
        self,
        engine: ImageCaptionEngine,
        pdf_pages: ImageCaptionPdfPages = ImageCaptionPdfPages.FIRST,
        pdf_max_pages: int = 10,
        pdf_dpi: int = 100,
    ) -> None:
        self.engine = engine
        self.pdf_pages = pdf_pages
        self.pdf_max_pages = pdf_max_pages  # cap for ImageCaptionPdfPages.ALL
        self.pdf_dpi = pdf_dpi  # enough for a caption, and far fewer tokens than OCR's 300

    def run(self, context: StageContext) -> None:
        if not context.is_image_or_scanned_pdf:
            return

        max_pages = 1 if self.pdf_pages == ImageCaptionPdfPages.FIRST else self.pdf_max_pages
        pages = load_page_images(context.path, context.job.file_type, self.pdf_dpi, max_pages)
        # TODO: make the pipeline async (stages awaited by the runner, several files per worker),
        # then await the engine here instead of blocking on run_sync.
        caption = run_sync(self.engine.caption(pages))

        logger.info("captioned %s with %s: %s", context.path, caption.model, caption.text)
        context.image_caption = caption
