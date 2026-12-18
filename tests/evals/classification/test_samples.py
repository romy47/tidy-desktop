"""Reading the manifest as samples."""

import json
from pathlib import Path

from evals.classification.samples import load_samples
from evals.datasets.fake_downloads.types import DatasetName
from tidy_desktop.classification.types import DocumentType


def write_manifest(path: Path, entries: list[dict[str, object]]) -> Path:
    path.write_text(json.dumps(entries))
    return path


def test_load_samples_reads_doc_type(tmp_path: Path) -> None:
    manifest = write_manifest(
        tmp_path / "m.json",
        [
            {"path": "Receipt-1.pdf", "category": "receipt", "format": "pdf",
             "doc_type": "receipt"},
            {"path": "IMG_1.jpg", "category": "photo", "format": "jpg", "doc_type": "photo",
             "dataset": "coco"},
        ],
    )  # fmt: skip
    samples = load_samples(tmp_path / "downloads", manifest)
    assert [(s.path.name, s.expected, s.dataset) for s in samples] == [
        ("Receipt-1.pdf", DocumentType.RECEIPT, DatasetName.FAKE_DOWNLOADS),
        ("IMG_1.jpg", DocumentType.PHOTO, DatasetName.COCO),
    ]
    assert samples[0].path == tmp_path / "downloads" / "Receipt-1.pdf"


def test_load_samples_skips_folders_duplicates_and_entries_without_type(tmp_path: Path) -> None:
    manifest = write_manifest(
        tmp_path / "m.json",
        [
            {"path": "Work/", "category": "nested_folder", "format": "folder",
             "doc_type": "other"},
            {"path": "a.pdf", "category": "receipt", "format": "pdf", "doc_type": "receipt"},
            {"path": "a (1).pdf", "category": "receipt", "format": "pdf", "doc_type": "receipt",
             "duplicate_of": "a.pdf"},
            {"path": "old.pdf", "category": "receipt", "format": "pdf"},
        ],
    )  # fmt: skip
    assert [s.path.name for s in load_samples(tmp_path, manifest)] == ["a.pdf"]
