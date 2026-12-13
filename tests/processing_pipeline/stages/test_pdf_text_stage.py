from pathlib import Path

import pytest
from pypdf.errors import PdfReadError
from reportlab.pdfgen.canvas import Canvas

from tidy_desktop.processing_pipeline.stages.pdf_text_stage import PdfTextStage
from tidy_desktop.processing_pipeline.types import ExtractedText, StageContext, TextSource
from tidy_desktop.processing_queue.types import Job


def make_context(path: Path, file_type: str | None = "pdf") -> StageContext:
    job = Job(file_id=1, path=str(path), folder=str(path.parent), file_type=file_type, attempts=1)
    return StageContext(job=job, path=path)


def write_pdf(path: Path, pages: list[str], encrypt: str | None = None) -> Path:
    """One page per string. An empty string makes a page with no text, like a scan."""
    canvas = Canvas(str(path), encrypt=encrypt)
    for page_text in pages:
        if page_text:
            canvas.drawString(72, 720, page_text)
        else:
            canvas.rect(72, 600, 200, 100, fill=1)
        canvas.showPage()
    canvas.save()
    return path


def test_extracts_text_from_every_page_in_order(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "invoice.pdf", ["Invoice 4417 from Acme", "Total due 120 EUR"])
    context = make_context(path)

    PdfTextStage().run(context)

    result = context.results["extract_text"]
    assert isinstance(result, ExtractedText)
    assert result.page_count == 2
    assert "Invoice 4417 from Acme" in result.text
    assert "Total due 120 EUR" in result.text
    assert result.text.index("Invoice") < result.text.index("Total")


def test_scanned_pdf_with_no_text_layer_gives_empty_text(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "scan.pdf", ["", ""])
    context = make_context(path)

    PdfTextStage().run(context)

    assert context.results["extract_text"] == ExtractedText(
        text="", page_count=2, source=TextSource.PYPDF
    )


@pytest.mark.parametrize("file_type", ["png", "docx", None])
def test_skips_files_that_are_not_pdfs(tmp_path: Path, file_type: str | None) -> None:
    path = tmp_path / "photo.png"
    path.write_bytes(b"not a pdf")
    context = make_context(path, file_type=file_type)

    PdfTextStage().run(context)

    assert "extract_text" not in context.results


def test_corrupt_pdf_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7\nthis file was cut off halfway")
    context = make_context(path)

    with pytest.raises(PdfReadError):
        PdfTextStage().run(context)


def test_password_protected_pdf_raises(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "locked.pdf", ["Bank statement"], encrypt="secret")
    context = make_context(path)

    with pytest.raises(PdfReadError):
        PdfTextStage().run(context)
