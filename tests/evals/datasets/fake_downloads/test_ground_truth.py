"""The manifest's expected text and EXIF match what is really in the generated files."""

import random
from datetime import datetime
from pathlib import Path

import pytest
from faker import Faker
from PIL import ExifTags
from pypdf import PdfReader

from evals.datasets.fake_downloads.content import WATERMARK, Doc, doc_text
from evals.datasets.fake_downloads.generate import generate
from evals.datasets.fake_downloads.photos import gps_ifd, random_location
from evals.datasets.fake_downloads.render import render_pdf, render_scanned_pdf
from evals.datasets.fake_downloads.types import (
    DatasetName,
    ExpectedInvoice,
    ExpectedLocation,
    ExpectedReceipt,
    ManifestEntry,
)
from tidy_desktop.classification.types import DocumentType
from tidy_desktop.processing_pipeline.core.types import StageContext
from tidy_desktop.processing_pipeline.stages.exif_stage import ExifStage
from tidy_desktop.processing_queue.types import Job

NOW = datetime(2026, 12, 1, 12, 0)
TEXT_FORMATS = ("pdf", "png", "jpg")


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[ManifestEntry]]:
    root = tmp_path_factory.mktemp("ground_truth") / "downloads"
    return root, generate(root, count=60, seed=3, now=NOW, scans=5)


def pdf_text(path: Path) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def squash(text: str) -> str:
    return " ".join(text.split())


def test_doc_text_reads_top_to_bottom() -> None:
    doc = Doc(
        stem="receipt",
        title="Receipt",
        subtitle="Cafe Example",
        rows=[("Latte", "$4.50"), ("", "Thank you")],
        footer="Paid by card",
    )
    assert doc_text(doc) == "\n".join(
        ["Receipt", "Cafe Example", "Latte $4.50", "Thank you", "Paid by card", WATERMARK]
    )


def test_doc_text_leaves_out_empty_parts() -> None:
    doc = Doc(stem="error", title="Finder", rows=[("Error code", "-36")])
    assert doc_text(doc) == "\n".join(["Finder", "Error code -36", WATERMARK])


def test_documents_in_text_formats_expect_their_text(
    generated: tuple[Path, list[ManifestEntry]],
) -> None:
    _, entries = generated
    documents = [e for e in entries if e.format in TEXT_FORMATS and e.category != "photo"]
    assert documents
    for entry in documents:
        assert entry.expected is not None, entry.path
        assert entry.expected.text, entry.path
        assert entry.expected.text.endswith(WATERMARK)


def test_other_files_expect_no_text(generated: tuple[Path, list[ManifestEntry]]) -> None:
    """An email or docx can still expect fields, but never text or EXIF to extract."""
    _, entries = generated
    for entry in entries:
        if entry.format not in TEXT_FORMATS and entry.expected is not None:
            assert entry.expected.text is None and entry.expected.photo is None, entry.path
            assert entry.expected.fields is not None, entry.path


FIELD_TYPES = {DocumentType.RECEIPT, DocumentType.INVOICE, DocumentType.BILL,
               DocumentType.TRAVEL_BOOKING}  # fmt: skip


def test_only_field_types_expect_fields(generated: tuple[Path, list[ManifestEntry]]) -> None:
    _, entries = generated
    for entry in entries:
        has_fields = entry.expected is not None and entry.expected.fields is not None
        dataset_file = entry.dataset == DatasetName.FAKE_DOWNLOADS and entry.format != "folder"
        clutter = entry.category in ("archive", "partial_download")
        if dataset_file and not clutter:
            assert has_fields == (entry.doc_type in FIELD_TYPES), entry.path


def test_expected_fields_are_printed(generated: tuple[Path, list[ManifestEntry]]) -> None:
    """Every field value can be read off the page, so an extractor can really find it."""
    _, entries = generated
    checked = 0
    for entry in entries:
        if entry.expected is None or entry.expected.fields is None or not entry.expected.text:
            continue
        text, fields = squash(entry.expected.text), entry.expected.fields
        assert f"{fields.total:,}" in text if fields.total else True, entry.path
        if isinstance(fields, ExpectedReceipt):
            assert fields.merchant in text and f"{fields.purchased_at:%H:%M}" in text, entry.path
        elif isinstance(fields, ExpectedInvoice):
            assert fields.issuer in text and fields.number in text, entry.path
            assert f"{fields.due:%b %d, %Y}" in text, entry.path
        else:
            assert fields.provider in text and fields.reference in text, entry.path
        checked += 1
    assert checked


def test_text_pdfs_hold_every_expected_line(generated: tuple[Path, list[ManifestEntry]]) -> None:
    root, entries = generated
    text_pdfs = [e for e in entries if e.format == "pdf" and e.scan_of is None]
    assert text_pdfs
    for entry in text_pdfs:
        assert entry.expected is not None and entry.expected.text is not None
        found = squash(pdf_text(root / entry.path))
        for line in entry.expected.text.splitlines():
            assert squash(line) in found, (entry.path, line)


def test_scanned_twins_point_to_a_text_pdf(generated: tuple[Path, list[ManifestEntry]]) -> None:
    _, entries = generated
    by_path = {entry.path: entry for entry in entries}
    scans = [entry for entry in entries if entry.scan_of]
    assert len(scans) == 5
    for scan in scans:
        assert scan.scan_of is not None
        original = by_path[scan.scan_of]
        assert scan.path == scan.scan_of.removesuffix(".pdf") + "_scanned.pdf"
        assert original.format == "pdf" and original.scan_of is None
        assert scan.category == original.category
        assert scan.expected == original.expected


def test_scanned_twins_have_no_text_layer(generated: tuple[Path, list[ManifestEntry]]) -> None:
    root, entries = generated
    for scan in (entry for entry in entries if entry.scan_of):
        assert scan.scan_of is not None
        assert pdf_text(root / scan.path).strip() == ""
        assert len(PdfReader(root / scan.path).pages) == len(PdfReader(root / scan.scan_of).pages)


def test_render_scanned_pdf_keeps_the_page_count(tmp_path: Path) -> None:
    doc = Doc(stem="invoice", title="Invoice", rows=[("Total", "$12.00")])
    source, scan = tmp_path / "invoice.pdf", tmp_path / "invoice_scanned.pdf"
    render_pdf(doc, source)
    render_scanned_pdf(source, scan, random.Random(1))
    assert scan.read_bytes().startswith(b"%PDF")
    assert len(PdfReader(scan).pages) == 1
    assert pdf_text(scan).strip() == ""


def test_photos_hold_the_expected_exif(generated: tuple[Path, list[ManifestEntry]]) -> None:
    root, entries = generated
    photos = [entry for entry in entries if entry.category == "photo"]
    assert photos
    for entry in photos:
        assert entry.expected is not None and entry.expected.photo is not None
        expected = entry.expected.photo
        context = StageContext(
            job=Job(file_id=1, path=entry.path, folder="", file_type="jpg", attempts=1),
            path=root / entry.path,
        )
        ExifStage().run(context)
        found = context.photo_metadata
        assert found is not None
        assert found.camera_make == expected.camera_make
        assert found.camera_model == expected.camera_model
        assert found.taken_at == expected.taken_at.replace(microsecond=0)
        assert found.location is not None
        assert found.location.latitude == pytest.approx(expected.location.latitude, abs=1e-5)
        assert found.location.longitude == pytest.approx(expected.location.longitude, abs=1e-5)


def test_random_location_is_a_valid_coordinate() -> None:
    fake = Faker()
    fake.seed_instance(1)
    for _ in range(20):
        location = random_location(fake)
        assert -90 <= location.latitude <= 90
        assert -180 <= location.longitude <= 180
        assert round(location.latitude, 6) == location.latitude


def test_gps_ifd_marks_south_and_west() -> None:
    tags = gps_ifd(ExpectedLocation(latitude=-33.8688, longitude=-151.2093))
    assert tags[ExifTags.GPS.GPSLatitudeRef] == "S"
    assert tags[ExifTags.GPS.GPSLongitudeRef] == "W"


def test_gps_ifd_marks_north_and_east() -> None:
    tags = gps_ifd(ExpectedLocation(latitude=38.7223, longitude=9.1393))
    assert tags[ExifTags.GPS.GPSLatitudeRef] == "N"
    assert tags[ExifTags.GPS.GPSLongitudeRef] == "E"
