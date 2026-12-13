from pathlib import Path

import pytest
from PIL import Image, UnidentifiedImageError
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

from tidy_desktop.processing_pipeline.ocr.types import OcrEngine
from tidy_desktop.processing_pipeline.stages.ocr_stage import OcrStage
from tidy_desktop.processing_pipeline.types import ExtractedText, StageContext, TextSource
from tidy_desktop.processing_queue.types import Job


class FakeOcrEngine(OcrEngine):
    """Answers "page 1", "page 2", ... and keeps the images it was given."""

    name = TextSource.TESSERACT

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

    assert context.results["ocr"] == ExtractedText(
        text="page 1", page_count=1, source=TextSource.TESSERACT
    )
    assert len(engine.images) == 1


def test_reads_every_page_of_a_scanned_pdf_in_order(tmp_path: Path) -> None:
    path = write_scanned_pdf(tmp_path / "contract.pdf", page_count=3)
    context = make_context(path, "pdf")
    context.results["extract_text"] = ExtractedText(text="", page_count=3, source=TextSource.PYPDF)
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    result = context.results["ocr"]
    assert isinstance(result, ExtractedText)
    assert result.page_count == 3
    assert result.text.index("page 1") < result.text.index("page 2") < result.text.index("page 3")


def test_renders_pdf_pages_at_the_given_dpi(tmp_path: Path) -> None:
    path = write_scanned_pdf(tmp_path / "contract.pdf", page_count=1)
    context = make_context(path, "pdf")
    context.results["extract_text"] = ExtractedText(text="", page_count=1, source=TextSource.PYPDF)
    engine = FakeOcrEngine()

    OcrStage(engine, pdf_dpi=144).run(context)

    # a letter page is 8.5 inches wide
    assert engine.images[0].width == pytest.approx(8.5 * 144, abs=2)


def test_skips_a_pdf_that_already_has_text(tmp_path: Path) -> None:
    path = write_scanned_pdf(tmp_path / "invoice.pdf", page_count=1)
    context = make_context(path, "pdf")
    context.results["extract_text"] = ExtractedText(
        text="Invoice 4417", page_count=1, source=TextSource.PYPDF
    )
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


def test_turns_an_image_upright_from_its_exif_orientation(tmp_path: Path) -> None:
    path = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90 degrees clockwise to display
    Image.new("RGB", (400, 300), "white").save(path, exif=exif)
    context = make_context(path, "jpg")
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    assert engine.images[0].size == (300, 400)


@pytest.mark.parametrize(("mode", "expected_mode"), [("L", "L"), ("CMYK", "RGB"), ("P", "RGB")])
def test_gives_the_engine_rgb_or_grayscale_images(
    tmp_path: Path, mode: str, expected_mode: str
) -> None:
    path = tmp_path / "scan.tiff"
    Image.new(mode, (40, 30)).save(path)
    context = make_context(path, "tiff")
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    assert engine.images[0].mode == expected_mode


def test_transparent_areas_become_white(tmp_path: Path) -> None:
    path = tmp_path / "screenshot.png"
    Image.new("RGBA", (40, 30), (0, 0, 0, 0)).save(path)
    context = make_context(path, "png")
    engine = FakeOcrEngine()

    OcrStage(engine).run(context)

    assert engine.images[0].mode == "RGB"
    assert engine.images[0].getpixel((0, 0)) == (255, 255, 255)
