import json
from pathlib import Path

from evals.datasets.fake_downloads.types import DatasetName
from evals.datasets.public.download import HF_DATASETS, SAMPLES_FILE, cord_text, load_cached
from evals.datasets.public.types import PublicSample


def test_every_public_dataset_has_a_source_and_license() -> None:
    assert set(HF_DATASETS) == set(DatasetName) - {DatasetName.FAKE_DOWNLOADS}
    for dataset in HF_DATASETS.values():
        assert "/" in dataset.repo_id
        assert dataset.license


def word(text: str, row_id: int, x: int, y: int) -> dict[str, object]:
    return {"text": text, "row_id": row_id, "quad": {"x1": x, "y1": y}}


def test_cord_text_puts_each_printed_row_on_its_own_line() -> None:
    ground_truth = json.dumps(
        {
            "valid_line": [
                {"words": [word("TOTAL", 9, 10, 300), word("4,500", 9, 200, 302)]},
                {"words": [word("Americano", 5, 40, 100)]},
                {"words": [word("1", 5, 10, 101), word("4,500", 5, 200, 99)]},
            ],
            "gt_parse": {},
        }
    )
    assert cord_text(ground_truth) == "1 Americano 4,500\nTOTAL 4,500"


def test_load_cached_reads_every_dataset_folder(tmp_path: Path) -> None:
    receipt = PublicSample(
        dataset=DatasetName.CORD, file="0001.jpg", category="receipt", text="TOTAL 12,000"
    )
    photo = PublicSample(
        dataset=DatasetName.COCO, file="0002.jpg", category="photo", captions=("a dog",)
    )
    for sample in (receipt, photo):
        folder = tmp_path / sample.dataset
        folder.mkdir()
        (folder / SAMPLES_FILE).write_text(sample.model_dump_json() + "\n")
    assert sorted(load_cached(tmp_path), key=lambda s: s.file) == [receipt, photo]


def test_load_cached_is_empty_before_make_eval_data(tmp_path: Path) -> None:
    assert load_cached(tmp_path / "missing") == []
