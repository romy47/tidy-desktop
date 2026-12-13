from pathlib import Path

import pytest
from PIL import Image, UnidentifiedImageError
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

from tidy_desktop.processing_pipeline.ocr.types import OcrEngine
from tidy_desktop.processing_pipeline.stages.ocr_stage import OcrStage, OcrText
from tidy_desktop.processing_pipeline.stages.pdf_text_stage import PdfText
from tidy_desktop.processing_pipeline.types import StageContext
from tidy_desktop.processing_queue.types import Job


class FakeOcrEngine(OcrEngine):
    """Answers "page 1", "page 2", ... and keeps the images it was given."""

    name = "fake"

    def __init__(self) -> None:
        self.images: list[Image.Image] = []

    def read_text(self, image: Image.Image) -> str:
        self.images.append(image)
        return f"page {len(self.images)}"


def make_context(path: Path, file_type: str | None) -> StageContext:
    job = Job(file_id=1, path=str(path), folder=str(path.parent), file_type=file_type, attempts=1)
    return StageContext(job=job, path=path)


def write_image(path: Path) -> Path:
    Image.new("RGB", (400, 300), "white").save(path)
    return path


def write_scanned_pdf(path: Path, page_count: int) -> Path:
    canvas = Canvas(str(path), pagesize=letter)
    for _ in range(page_count):
        canvas.rect(72, 600, 200, 100, fill=1)
        canvas.showPage()
    canvas.save()
    return path


@pytest.mark.parametrize("file_type", ["png", "jpg"])
def test_reads_text_from_an_image(tmp_path: Path, file_type: str) -> None:
    path = write_image(tmp_path / f"receipt.{file_type}")
    context = make_context(path, file_type)
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    assert context.results["ocr"] == OcrText(text="page 1", page_count=1, engine="fake")
    assert len(engine.images) == 1


def test_reads_every_page_of_a_scanned_pdf_in_order(tmp_path: Path) -> None:
    path = write_scanned_pdf(tmp_path / "contract.pdf", page_count=3)
    context = make_context(path, "pdf")
    context.results["extract_text"] = PdfText(text="", page_count=3)
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    result = context.results["ocr"]
    assert isinstance(result, OcrText)
    assert result.page_count == 3
    assert result.text.index("page 1") < result.text.index("page 2") < result.text.index("page 3")


def test_renders_pdf_pages_at_the_given_dpi(tmp_path: Path) -> None:
    path = write_scanned_pdf(tmp_path / "contract.pdf", page_count=1)
    context = make_context(path, "pdf")
    context.results["extract_text"] = PdfText(text="", page_count=1)
    engine = FakeOcrEngine()

    OcrStage(engine, pdf_dpi=144).run(context)

    # a letter page is 8.5 inches wide
    assert engine.images[0].width == pytest.approx(8.5 * 144, abs=2)


def test_skips_a_pdf_that_already_has_text(tmp_path: Path) -> None:
    path = write_scanned_pdf(tmp_path / "invoice.pdf", page_count=1)
    context = make_context(path, "pdf")
    context.results["extract_text"] = PdfText(text="Invoice 4417", page_count=1)
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    assert "ocr" not in context.results
    assert engine.images == []


@pytest.mark.parametrize("file_type", ["docx", "zip", None])
def test_skips_files_that_are_not_images_or_pdfs(tmp_path: Path, file_type: str | None) -> None:
    path = tmp_path / "notes.docx"
    path.write_bytes(b"not an image")
    context = make_context(path, file_type)
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    assert "ocr" not in context.results
    assert engine.images == []


def test_corrupt_image_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\nthis file was cut off halfway")
    context = make_context(path, "png")

    with pytest.raises(UnidentifiedImageError):
        OcrStage(FakeOcrEngine()).run(context)
