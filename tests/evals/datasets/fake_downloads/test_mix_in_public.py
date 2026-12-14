"""Downloaded public samples land in the fake Downloads folder with their right answers."""

from datetime import datetime
from pathlib import Path

from PIL import Image

from evals.datasets.fake_downloads.generate import generate
from evals.datasets.fake_downloads.types import DatasetName, ManifestEntry
from evals.datasets.public.download import SAMPLES_FILE
from evals.datasets.public.types import PublicSample

NOW = datetime(2026, 12, 1, 12, 0)
RECEIPT = PublicSample(
    dataset=DatasetName.CORD, file="0001.jpg", category="receipt", text="1 Americano\nTOTAL 4,500"
)
PHOTO = PublicSample(
    dataset=DatasetName.COCO,
    file="0002.jpg",
    category="photo",
    captions=("a dog runs on the beach", "a brown dog near the sea"),
)
SCREEN = PublicSample(
    dataset=DatasetName.SCREEN2WORDS,
    file="0003.png",
    category="screenshot",
    captions=("login page of a banking app",),
)


def write_cache(cache: Path) -> None:
    for sample in (RECEIPT, PHOTO, SCREEN):
        folder = cache / sample.dataset
        folder.mkdir(parents=True)
        Image.new("RGB", (400, 600), "white").save(folder / sample.file)
        (folder / SAMPLES_FILE).write_text(sample.model_dump_json() + "\n")


def public_entries(tmp_path: Path) -> dict[DatasetName, ManifestEntry]:
    write_cache(tmp_path / "cache")
    entries = generate(
        tmp_path / "downloads", count=5, seed=1, now=NOW, public_dir=tmp_path / "cache"
    )
    return {e.dataset: e for e in entries if e.dataset != DatasetName.FAKE_DOWNLOADS}


def test_every_public_sample_is_mixed_in(tmp_path: Path) -> None:
    entries = public_entries(tmp_path)
    assert set(entries) == {DatasetName.CORD, DatasetName.COCO, DatasetName.SCREEN2WORDS}
    for entry in entries.values():
        assert (tmp_path / "downloads" / entry.path).is_file()


def test_receipts_expect_their_text(tmp_path: Path) -> None:
    receipt = public_entries(tmp_path)[DatasetName.CORD]
    assert receipt.category == "receipt"
    assert receipt.format == "jpg"
    assert receipt.path.startswith("IMG_")
    assert receipt.expected is not None
    assert receipt.expected.text == "1 Americano\nTOTAL 4,500"


def test_photos_and_screenshots_expect_their_captions(tmp_path: Path) -> None:
    entries = public_entries(tmp_path)
    photo, screen = entries[DatasetName.COCO], entries[DatasetName.SCREEN2WORDS]
    assert photo.expected is not None and photo.expected.captions == PHOTO.captions
    assert screen.expected is not None and screen.expected.captions == SCREEN.captions
    assert screen.format == "png"
    assert screen.path.startswith("Screenshot ")


def test_without_a_cache_everything_is_generated(tmp_path: Path) -> None:
    entries = generate(
        tmp_path / "downloads", count=5, seed=1, now=NOW, public_dir=tmp_path / "missing"
    )
    assert {entry.dataset for entry in entries} == {DatasetName.FAKE_DOWNLOADS}
