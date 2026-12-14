"""Types shared by the pipeline: what a stage looks like and what it receives."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from tidy_desktop.processing_queue.types import Job

IMAGE_FILE_TYPES = frozenset({"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp", "heic", "heif"})


class TextSource(StrEnum):
    """What pulled the text out of a file, saved in ExtractedText.source."""

    PYPDF = "pypdf"  # the text layer of a PDF
    TESSERACT = "tesseract"  # OCR
    VISION_MODEL = "vision_model"  # OCR by a vision LLM, see VisionOcrEngine


@dataclass(frozen=True)
class ExtractedText:
    """Text a stage pulled out of a file, saved by extract_text and ocr."""

    text: str  # every page's text, in page order; empty when nothing was found
    page_count: int  # 1 for an image
    source: TextSource


@dataclass(frozen=True)
class GpsLocation:
    """Where a photo was taken, in decimal degrees. South and west are negative."""

    latitude: float
    longitude: float


@dataclass(frozen=True)
class PhotoMetadata:
    """What the exif stage found in a photo. A field is None if its tag is missing or unreadable."""

    taken_at: datetime | None  # local time on the camera, with no time zone
    camera_make: str | None
    camera_model: str | None
    location: GpsLocation | None
    width: int
    height: int


@dataclass(frozen=True)
class ImageCaption:
    """What the image_caption stage says an image or scanned PDF shows."""

    text: str  # a short description of what is shown, not text read from the file
    model: str  # the model that wrote it, e.g. "gemma4:e4b"
    page_count: int  # pages the caption covers: 1 for an image


@dataclass
class StageContext:
    """Passed through every stage of one run. A stage reads earlier results and adds its own."""

    job: Job
    path: Path
    pdf_text: ExtractedText | None = None  # saved by extract_text
    ocr_text: ExtractedText | None = None  # saved by ocr
    photo_metadata: PhotoMetadata | None = None  # saved by exif
    image_caption: ImageCaption | None = None  # saved by image_caption

    @property
    def is_image_or_scanned_pdf(self) -> bool:
        """True for an image, or a PDF that extract_text found no text in."""
        if self.job.file_type in IMAGE_FILE_TYPES:
            return True
        if self.job.file_type == "pdf":
            return self.pdf_text is not None and self.pdf_text.text == ""
        return False

    @property
    def text(self) -> str | None:
        """The file's text for later stages: OCR text if any, else PDF text, else None."""
        for extracted in (self.ocr_text, self.pdf_text):
            if extracted is not None and extracted.text:
                return extracted.text
        return None


class Stage(Protocol):
    """One step of processing a file, like extracting text or picking a category.

    Raising any exception fails the whole run, and the queue decides whether to retry.
    """

    name: str

    def run(self, context: StageContext) -> None: ...
