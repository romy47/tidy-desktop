"""Types shared by the image caption engines and stage."""

from enum import StrEnum
from typing import Protocol

from PIL.Image import Image

from tidy_desktop.processing_pipeline.core.types import ImageCaption


class ImageCaptionPdfPages(StrEnum):
    """Which pages of a scanned PDF the image_caption stage looks at."""

    FIRST = "first"
    ALL = "all"  # up to IMAGE_CAPTION_PDF_MAX_PAGES


class ImageCaptionEngine(Protocol):
    """Describes what images show. Implemented by LlmImageCaptionEngine."""

    async def caption(self, images: list[Image]) -> ImageCaption:
        """One caption for all the images together, e.g. every page of one scanned PDF."""
        ...
