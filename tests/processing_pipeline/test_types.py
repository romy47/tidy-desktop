from pathlib import Path

from tidy_desktop.processing_pipeline.types import ExtractedText, StageContext, TextSource
from tidy_desktop.processing_queue.types import Job


def make_context() -> StageContext:
    path = Path("/downloads/contract.pdf")
    job = Job(file_id=1, path=str(path), folder=str(path.parent), file_type="pdf", attempts=1)
    return StageContext(job=job, path=path)


def test_text_is_none_before_any_text_is_extracted() -> None:
    assert make_context().text is None


def test_text_comes_from_the_pdf_text_layer() -> None:
    context = make_context()
    context.results["extract_text"] = ExtractedText(
        text="Invoice 4417", page_count=1, source=TextSource.PYPDF
    )

    assert context.text == "Invoice 4417"


def test_text_prefers_ocr_over_an_empty_pdf_text_layer() -> None:
    context = make_context()
    context.results["extract_text"] = ExtractedText(text="", page_count=1, source=TextSource.PYPDF)
    context.results["ocr"] = ExtractedText(
        text="Lease agreement", page_count=1, source=TextSource.TESSERACT
    )

    assert context.text == "Lease agreement"


def test_text_falls_back_to_pdf_text_when_ocr_found_nothing() -> None:
    context = make_context()
    context.results["extract_text"] = ExtractedText(
        text="Invoice 4417", page_count=1, source=TextSource.PYPDF
    )
    context.results["ocr"] = ExtractedText(text="", page_count=1, source=TextSource.TESSERACT)

    assert context.text == "Invoice 4417"


def test_text_is_none_when_nothing_was_found() -> None:
    context = make_context()
    context.results["extract_text"] = ExtractedText(text="", page_count=2, source=TextSource.PYPDF)
    context.results["ocr"] = ExtractedText(text="", page_count=2, source=TextSource.TESSERACT)

    assert context.text is None
