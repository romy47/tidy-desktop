from pathlib import Path

import pytest
from PIL import Image, UnidentifiedImageError
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

from tidy_desktop.processing_pipeline.core.types import (
    ExtractedText,
    ImageCaption,
    StageContext,
    TextSource,
)
from tidy_desktop.processing_pipeline.engines.image_caption.types import (
    ImageCaptionEngine,
    ImageCaptionPdfPages,
)
from tidy_desktop.processing_pipeline.stages.image_caption_stage import ImageCaptionStage
from tidy_desktop.processing_queue.types import Job


class FakeImageCaptionEngine(ImageCaptionEngine):
    """Answers "a test image" and keeps the images it was given."""

    def __init__(self) -> None:
        self.images: list[Image.Image] = []

    async def caption(self, images: list[Image.Image]) -> ImageCaption:
        self.images = images
        return ImageCaption(text="a test image", model="fake-vision-1", page_count=len(images))


def make_context(path: Path, file_type: str | None) -> StageContext:
    job = Job(file_id=1, path=str(path), folder=str(path.parent), file_type=file_type, attempts=1)
    return StageContext(job=job, path=path)


def write_image(path: Path) -> Path:
    Image.new("RGB", (400, 300), "white").save(path)
    return path


def write_scanned_pdf(path: Path, page_count: int) -> StageContext:
    canvas = Canvas(str(path), pagesize=letter)
    for _ in range(page_count):
        canvas.rect(72, 600, 200, 100, fill=1)
        canvas.showPage()
    canvas.save()
    context = make_context(path, "pdf")
    context.pdf_text = ExtractedText(text="", page_count=page_count, source=TextSource.PYPDF)
    return context


@pytest.mark.parametrize("file_type", ["png", "jpg", "heic"])
def test_captions_an_image(tmp_path: Path, file_type: str) -> None:
    context = make_context(write_image(tmp_path / f"photo.{file_type}"), file_type)
    engine = FakeImageCaptionEngine()

    ImageCaptionStage(engine).run(context)

    assert context.image_caption == ImageCaption(
        text="a test image", model="fake-vision-1", page_count=1
    )
    assert [image.size for image in engine.images] == [(400, 300)]


def test_captions_only_the_first_page_of_a_scanned_pdf_by_default(tmp_path: Path) -> None:
    context = write_scanned_pdf(tmp_path / "contract.pdf", page_count=3)
    engine = FakeImageCaptionEngine()

    ImageCaptionStage(engine).run(context)

    assert len(engine.images) == 1
    assert context.image_caption is not None
    assert context.image_caption.page_count == 1


def test_captions_every_page_of_a_scanned_pdf_up_to_the_max(tmp_path: Path) -> None:
    context = write_scanned_pdf(tmp_path / "contract.pdf", page_count=5)
    engine = FakeImageCaptionEngine()

    ImageCaptionStage(engine, pdf_pages=ImageCaptionPdfPages.ALL, pdf_max_pages=3).run(context)

    assert len(engine.images) == 3
    assert context.image_caption is not None
    assert context.image_caption.page_count == 3


def test_renders_pdf_pages_at_the_given_dpi(tmp_path: Path) -> None:
    context = write_scanned_pdf(tmp_path / "contract.pdf", page_count=1)
    engine = FakeImageCaptionEngine()

    ImageCaptionStage(engine, pdf_dpi=72).run(context)

    # a letter page is 8.5 inches wide
    assert engine.images[0].width == pytest.approx(8.5 * 72, abs=2)


def test_skips_a_pdf_that_already_has_text(tmp_path: Path) -> None:
    context = write_scanned_pdf(tmp_path / "invoice.pdf", page_count=1)
    context.pdf_text = ExtractedText(text="Invoice 4417", page_count=1, source=TextSource.PYPDF)
    engine = FakeImageCaptionEngine()

    ImageCaptionStage(engine).run(context)

    assert context.image_caption is None
    assert engine.images == []


@pytest.mark.parametrize("file_type", ["docx", "zip", None])
def test_skips_files_that_are_not_images_or_pdfs(tmp_path: Path, file_type: str | None) -> None:
    path = tmp_path / "notes.docx"
    path.write_bytes(b"not an image")
    context = make_context(path, file_type)
    engine = FakeImageCaptionEngine()

    ImageCaptionStage(engine).run(context)

    assert context.image_caption is None
    assert engine.images == []


def test_corrupt_image_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\nthis file was cut off halfway")

    with pytest.raises(UnidentifiedImageError):
        ImageCaptionStage(FakeImageCaptionEngine()).run(make_context(path, "png"))
