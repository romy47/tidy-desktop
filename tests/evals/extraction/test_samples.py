import json
from datetime import datetime
from pathlib import Path

from evals.datasets.fake_downloads.types import (
    DatasetName,
    Expected,
    ExpectedLocation,
    ExpectedPhoto,
    ManifestEntry,
)
from evals.extraction.samples import load_samples
from evals.extraction.types import Sample, Task

PHOTO = ExpectedPhoto(
    camera_make="Google",
    camera_model="Pixel 8",
    taken_at=datetime(2026, 5, 1, 9, 30),
    location=ExpectedLocation(latitude=1.0, longitude=2.0),
)
TEXT = Expected(text="Invoice\nTotal $12.00")
ENTRIES = [
    ManifestEntry(path="Invoice-1.pdf", category="invoice", format="pdf", expected=TEXT),
    ManifestEntry(
        path="Invoice-1_scanned.pdf",
        category="invoice",
        format="pdf",
        scan_of="Invoice-1.pdf",
        expected=TEXT,
    ),
    ManifestEntry(
        path="Screenshot 2026-11-03 at 22.05.49.png",
        category="boarding_pass",
        format="png",
        expected=Expected(text="Boarding pass"),
    ),
    ManifestEntry(
        path="IMG_1234.jpg", category="photo", format="jpg", expected=Expected(photo=PHOTO)
    ),
    ManifestEntry(
        path="IMG_1234 (1).jpg",
        category="photo",
        format="jpg",
        duplicate_of="IMG_1234.jpg",
        expected=Expected(photo=PHOTO),
    ),
    ManifestEntry(
        path="IMG_5678.jpg",
        category="receipt",
        format="jpg",
        dataset=DatasetName.CORD,
        expected=Expected(text="TOTAL 4,500"),
    ),
    ManifestEntry(
        path="IMG_9012.jpg",
        category="photo",
        format="jpg",
        dataset=DatasetName.COCO,
        expected=Expected(captions=("a dog runs on the beach",)),
    ),
    ManifestEntry(path="Order.eml", category="receipt", format="eml"),
    ManifestEntry(path="Archive.zip", category="archive", format="zip"),
]


def load(tmp_path: Path) -> dict[str, Sample]:
    manifest = tmp_path / "fake_downloads.manifest.json"
    manifest.write_text(json.dumps([entry.model_dump(mode="json") for entry in ENTRIES]))
    samples = load_samples(tmp_path / "fake_downloads", manifest)
    return {sample.id: sample for sample in samples}


def test_only_files_with_something_to_extract_and_no_duplicates(tmp_path: Path) -> None:
    assert set(load(tmp_path)) == {
        "fake_downloads/Invoice-1.pdf",
        "fake_downloads/Invoice-1_scanned.pdf",
        "fake_downloads/Screenshot 2026-11-03 at 22.05.49.png",
        "fake_downloads/IMG_1234.jpg",
        "fake_downloads/IMG_5678.jpg",
        "fake_downloads/IMG_9012.jpg",
    }


def test_text_pdfs_test_pdf_text(tmp_path: Path) -> None:
    sample = load(tmp_path)["fake_downloads/Invoice-1.pdf"]
    assert sample.dataset == DatasetName.FAKE_DOWNLOADS
    assert sample.path == tmp_path / "fake_downloads" / "Invoice-1.pdf"
    assert sample.file_type == "pdf"
    assert sample.tasks == {Task.PDF_TEXT}
    assert sample.expected_text == "Invoice\nTotal $12.00"


def test_scans_test_ocr_and_captions_and_point_to_their_original(tmp_path: Path) -> None:
    sample = load(tmp_path)["fake_downloads/Invoice-1_scanned.pdf"]
    assert sample.tasks == {Task.OCR, Task.CAPTION}
    assert sample.scan_of == "fake_downloads/Invoice-1.pdf"
    assert sample.expected_text == "Invoice\nTotal $12.00"


def test_screenshots_test_ocr_and_captions_with_the_category_as_keyword(tmp_path: Path) -> None:
    sample = load(tmp_path)["fake_downloads/Screenshot 2026-11-03 at 22.05.49.png"]
    assert sample.tasks == {Task.OCR, Task.CAPTION}
    assert sample.category == "boarding_pass"
    assert sample.keywords == ("boarding pass",)


def test_photos_test_exif_and_captions(tmp_path: Path) -> None:
    sample = load(tmp_path)["fake_downloads/IMG_1234.jpg"]
    assert sample.tasks == {Task.EXIF, Task.CAPTION}
    assert sample.expected_photo == PHOTO


def test_public_receipts_test_ocr_and_captions(tmp_path: Path) -> None:
    sample = load(tmp_path)["fake_downloads/IMG_5678.jpg"]
    assert sample.dataset == DatasetName.CORD
    assert sample.tasks == {Task.OCR, Task.CAPTION}
    assert sample.expected_text == "TOTAL 4,500"
    assert sample.keywords == ("receipt",)


def test_public_photos_test_captions_against_their_references(tmp_path: Path) -> None:
    sample = load(tmp_path)["fake_downloads/IMG_9012.jpg"]
    assert sample.dataset == DatasetName.COCO
    assert sample.tasks == {Task.CAPTION}
    assert sample.reference_captions == ("a dog runs on the beach",)
