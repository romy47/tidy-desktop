"""Pulls the text layer out of PDFs, so later stages can read what a document says."""

import logging
from dataclasses import dataclass

from pypdf import PdfReader

from tidy_desktop.processing_pipeline.types import Stage, StageContext

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PdfText:
    """What the stage saves in context.results["extract_text"]."""

    text: str  # every page's text, in page order; empty for a scanned PDF with no text layer
    page_count: int


class PdfTextStage(Stage):
    """Extracts text from PDF files and skips every other file type.

    A corrupt or password-protected PDF raises, so the queue retries it and then marks it failed.
    """

    name = "extract_text"

    def run(self, context: StageContext) -> None:
        if context.job.file_type != "pdf":
            return

        reader = PdfReader(context.path)
        page_texts = [page.extract_text().strip() for page in reader.pages]
        text = "\n\n".join(page_text for page_text in page_texts if page_text)

        logger.info("extracted %d characters from %s", len(text), context.path)
        context.results[self.name] = PdfText(text=text, page_count=len(reader.pages))
