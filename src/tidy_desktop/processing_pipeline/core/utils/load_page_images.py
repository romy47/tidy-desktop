"""Opens an image or a PDF as page images, for stages that look at a file's pages."""

from itertools import islice
from pathlib import Path

import pypdfium2
from PIL import Image as PILImage
from PIL import ImageOps
from PIL.Image import Image

PAGE_IMAGE_MODES = frozenset({"RGB", "L"})
PDF_POINTS_PER_INCH = 72


def load_page_images(
    path: Path, file_type: str | None, pdf_dpi: int, max_pages: int | None = None
) -> list[Image]:
    """The image turned upright, or the PDF's pages rendered at pdf_dpi, at most max_pages.

    Every page is RGB or grayscale, with transparent areas made white.
    """
    if file_type == "pdf":
        return _render_pdf_pages(path, pdf_dpi, max_pages)
    with PILImage.open(path) as image:
        return [_to_rgb_or_grayscale(ImageOps.exif_transpose(image))]


def _render_pdf_pages(path: Path, dpi: int, max_pages: int | None) -> list[Image]:
    scale = dpi / PDF_POINTS_PER_INCH
    pdf = pypdfium2.PdfDocument(path)
    try:
        pages = islice(pdf, max_pages)
        return [_to_rgb_or_grayscale(page.render(scale=scale).to_pil()) for page in pages]
    finally:
        pdf.close()


def _to_rgb_or_grayscale(image: Image) -> Image:
    """An RGB or grayscale copy that no longer depends on the open file or PDF.

    Transparent areas become white, so dark text on a transparent screenshot stays readable.
    """
    if image.mode in PAGE_IMAGE_MODES:
        return image.copy()
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        background = PILImage.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
