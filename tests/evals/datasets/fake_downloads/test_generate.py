"""The fake file generator writes what its manifest says, and only realistic pairs."""

import csv
import tarfile
import zipfile
from datetime import datetime
from email import message_from_bytes
from pathlib import Path

import py7zr
import pytest
from PIL import Image

from evals.datasets.fake_downloads.categories import CATEGORIES
from evals.datasets.fake_downloads.doc_types import doc_type_for
from evals.datasets.fake_downloads.generate import generate
from evals.datasets.fake_downloads.types import ManifestEntry

NOW = datetime(2026, 12, 1, 12, 0)


@pytest.fixture
def entries(tmp_path: Path) -> list[ManifestEntry]:
    return generate(tmp_path / "downloads", count=30, seed=1, now=NOW)


def test_every_manifest_path_exists(tmp_path: Path, entries: list[ManifestEntry]) -> None:
    for entry in entries:
        assert (tmp_path / "downloads" / entry.path).exists(), entry.path


def test_every_file_on_disk_has_a_label(tmp_path: Path, entries: list[ManifestEntry]) -> None:
    root = tmp_path / "downloads"
    on_disk = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    labelled = {entry.path for entry in entries if entry.format != "folder"}
    assert on_disk == labelled


def test_every_category_shows_up(entries: list[ManifestEntry]) -> None:
    assert {entry.category for entry in entries} == set(CATEGORIES)


def test_every_entry_has_its_doc_type(entries: list[ManifestEntry]) -> None:
    """Copies, scans and files inside folders too, not only top-level items."""
    for entry in entries:
        assert entry.doc_type == doc_type_for(entry.category), entry.path


def test_formats_are_ones_the_category_allows(entries: list[ManifestEntry]) -> None:
    for entry in entries:
        assert entry.format in CATEGORIES[entry.category]["formats"], entry


def test_same_seed_gives_same_files(tmp_path: Path, entries: list[ManifestEntry]) -> None:
    again = generate(tmp_path / "again", count=30, seed=1, now=NOW)
    assert again == entries


def test_files_open_as_their_format(tmp_path: Path, entries: list[ManifestEntry]) -> None:
    for entry in entries:
        path = tmp_path / "downloads" / entry.path
        if entry.format in ("png", "jpg"):
            with Image.open(path) as image:
                assert image.format == {"png": "PNG", "jpg": "JPEG"}[entry.format]
        elif entry.format == "pdf":
            assert path.read_bytes().startswith(b"%PDF")
        elif entry.format == "eml":
            assert message_from_bytes(path.read_bytes())["Subject"]
        elif entry.format == "csv":
            with path.open(newline="") as file:
                assert len(next(csv.reader(file))) >= 2  # a header with columns
        elif entry.format in ("ics", "vcf"):
            first_line = {"ics": "BEGIN:VCALENDAR", "vcf": "BEGIN:VCARD"}[entry.format]
            assert path.read_text().splitlines()[0] == first_line
        elif entry.format in ("docx", "xlsx", "pptx"):
            # Office files are zip archives with a list of their parts inside.
            with zipfile.ZipFile(path) as archive:
                assert "[Content_Types].xml" in archive.namelist()


def test_duplicates_match_their_original(tmp_path: Path, entries: list[ManifestEntry]) -> None:
    root = tmp_path / "downloads"
    copies = [entry for entry in entries if entry.duplicate_of]
    assert copies
    for copy in copies:
        assert copy.duplicate_of is not None
        assert (root / copy.path).read_bytes() == (root / copy.duplicate_of).read_bytes()


def test_archives_hold_files(tmp_path: Path, entries: list[ManifestEntry]) -> None:
    for entry in entries:
        path = tmp_path / "downloads" / entry.path
        if entry.format == "zip":
            with zipfile.ZipFile(path) as archive:
                assert archive.namelist()
        elif entry.format == "tar.gz":
            with tarfile.open(path) as archive:
                assert archive.getnames()
        elif entry.format == "7z":
            with py7zr.SevenZipFile(path) as archive:
                assert archive.getnames()


def test_refuses_a_folder_that_is_not_empty(tmp_path: Path) -> None:
    (tmp_path / "keep-me.txt").write_text("hi")
    with pytest.raises(FileExistsError):
        generate(tmp_path, count=1, seed=1, now=NOW)
