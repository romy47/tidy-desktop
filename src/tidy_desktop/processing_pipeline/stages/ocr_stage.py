"""Reads the text in images and scanned PDFs, so later stages can read what they say."""

import logging

import pypdfium2
from PIL import Image as PILImage
from PIL import ImageOps
from PIL.Image import Image

from tidy_desktop.processing_pipeline.ocr.types import OcrEngine
from tidy_desktop.processing_pipeline.types import ExtractedText, Stage, StageContext

logger = logging.getLogger(__name__)

IMAGE_FILE_TYPES = frozenset({"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"})
OCR_IMAGE_MODES = frozenset({"RGB", "L"})
PDF_POINTS_PER_INCH = 72


class OcrStage(Stage):
    """Runs OCR on images, and on PDFs that extract_text found no text in. Skips everything else.

    Must run after PdfTextStage. A corrupt image or PDF raises, so the queue retries it.
    """

    name = "ocr"

    def __init__(self, engine: OcrEngine, pdf_dpi: int = 300) -> None:
        self.engine = engine
        self.pdf_dpi = pdf_dpi  # resolution scanned PDF pages are rendered at before OCR

    def run(self, context: StageContext) -> None:
        if not self._needs_ocr(context):
            return

        pages = self._load_pages(context)
        page_texts = [self.engine.read_text(page) for page in pages]
        text = "\n\n".join(page_text for page_text in page_texts if page_text)

        logger.info("read %d characters from %s with %s", len(text), context.path, self.engine.name)
        context.results[self.name] = ExtractedText(
            text=text, page_count=len(pages), source=self.engine.name
        )

    def _needs_ocr(self, context: StageContext) -> bool:
        """True for an image, or a PDF whose extract_text result has empty text."""
        if context.job.file_type in IMAGE_FILE_TYPES:
            return True
        if context.job.file_type == "pdf":
            pdf_text = context.results.get("extract_text")
            return isinstance(pdf_text, ExtractedText) and pdf_text.text == ""
        return False

    def _load_pages(self, context: StageContext) -> list[Image]:
        """The image itself, or every page of the PDF rendered at pdf_dpi."""
        if context.job.file_type == "pdf":
            return self._render_pdf_pages(context)
        with PILImage.open(context.path) as image:
            return [_prepare_for_ocr(ImageOps.exif_transpose(image))]

    def _render_pdf_pages(self, context: StageContext) -> list[Image]:
        scale = self.pdf_dpi / PDF_POINTS_PER_INCH
        pdf = pypdfium2.PdfDocument(context.path)
        try:
            return [_prepare_for_ocr(page.render(scale=scale).to_pil()) for page in pdf]
        finally:
            pdf.close()


def _prepare_for_ocr(image: Image) -> Image:
    """An RGB or grayscale copy that no longer depends on the open file or PDF.

    Transparent areas become white, so dark text on a transparent screenshot stays readable.
    """
    if image.mode in OCR_IMAGE_MODES:
        return image.copy()
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        background = PILImage.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
