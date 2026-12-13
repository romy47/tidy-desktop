"""Types shared by the pipeline: what a stage looks like and what it receives."""

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from tidy_desktop.processing_queue.types import Job


class TextSource(StrEnum):
    """What pulled the text out of a file, saved in ExtractedText.source."""

    PYPDF = "pypdf"  # the text layer of a PDF
    TESSERACT = "tesseract"  # OCR


@dataclass(frozen=True)
class ExtractedText:
    """Text a stage pulled out of a file, saved by extract_text and ocr."""

    text: str  # every page's text, in page order; empty when nothing was found
    page_count: int  # 1 for an image
    source: TextSource


@dataclass
class StageContext:
    """Passed through every stage of one run. A stage reads earlier results and adds its own."""

    job: Job
    path: Path
    # Results keyed by stage name, e.g. {"extract_text": "..."}. Later stages read earlier ones.
    results: dict[str, Any] = field(default_factory=dict)

    @property
    def text(self) -> str | None:
        """The file's text for later stages: OCR text if any, else PDF text, else None."""
        for stage_name in ("ocr", "extract_text"):
            extracted = self.results.get(stage_name)
            if isinstance(extracted, ExtractedText) and extracted.text:
                return extracted.text
        return None


class Stage(Protocol):
    """One step of processing a file, like extracting text or picking a category.

    Raising any exception fails the whole run, and the queue decides whether to retry.
    """

    name: str

    def run(self, context: StageContext) -> None: ...
