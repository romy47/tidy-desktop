"""make eval-data: download small, fixed samples of public datasets.

make fake-files then mixes them into the fake Downloads folder, with their right answers in the
manifest. Files stay in a git-ignored cache and are never committed. Licenses are in HF_DATASETS.

Reads the datasets' parquet files on Hugging Face directly, a few row groups at a time, so a
sample of 50 downloads tens of megabytes instead of whole multi-gigabyte splits.
"""

import argparse
import io
import json
import math
import random
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem
from PIL import Image

from evals.datasets.fake_downloads.types import DatasetName
from evals.datasets.public.types import HfDataset, PublicSample

CACHE_DIR = Path(".cache/eval_data")
SAMPLES_FILE = "samples.jsonl"  # one PublicSample per line, in each dataset's cache folder
ROWS_PER_ROW_GROUP = 10  # spread a sample over several row groups, for variety

HF_DATASETS: dict[DatasetName, HfDataset] = {
    DatasetName.CORD: HfDataset(
        repo_id="naver-clova-ix/cord-v2", split="test", license="CC BY 4.0"
    ),
    DatasetName.RVL_CDIP: HfDataset(
        repo_id="jordyvl/rvl_cdip_100_examples_per_class",
        split="test",
        license="research use; documents from the Legacy Tobacco Document Library",
    ),
    DatasetName.SCREEN2WORDS: HfDataset(
        repo_id="bevaya/RICO-Screen2Words", split="test", license="CC BY 4.0"
    ),
    DatasetName.COCO: HfDataset(
        repo_id="lmms-lab/COCO-Caption",
        split="val",
        license="captions CC BY 4.0; images under their Flickr terms",
    ),
}

# The 16 RVL-CDIP labels, in the dataset's label order.
RVL_CDIP_LABELS = [
    "letter", "form", "email", "handwritten", "advertisement", "scientific_report",
    "scientific_publication", "specification", "file_folder", "news_article", "budget",
    "invoice", "presentation", "questionnaire", "resume", "memo",
]  # fmt: skip


def download(dataset: DatasetName, cache_dir: Path, count: int, seed: int) -> list[PublicSample]:
    """Read count rows picked with seed, save their files and a samples.jsonl.

    Same seed, same rows. Skips the download when the cache already holds them.
    """
    folder = cache_dir / dataset
    samples_file = folder / SAMPLES_FILE
    if samples_file.exists():
        cached = _read_samples(samples_file)
        if len(cached) >= count:
            return cached

    source = HF_DATASETS[dataset]
    columns, to_sample = PARSERS[dataset]
    fs = HfFileSystem()
    files = sorted(fs.glob(f"datasets/{source.repo_id}/**/{source.split}-*.parquet"))
    if not files:
        raise FileNotFoundError(f"no {source.split} parquet files in {source.repo_id}")

    rng = random.Random(seed)
    groups = [(file, group) for file in files for group in range(_row_groups(fs, file))]
    rng.shuffle(groups)

    folder.mkdir(parents=True, exist_ok=True)
    per_group = max(ROWS_PER_ROW_GROUP, math.ceil(count / len(groups)))
    samples: list[PublicSample] = []
    for file, group in groups:
        with fs.open(file) as handle:
            rows = pq.ParquetFile(handle).read_row_group(group, columns=columns).to_pylist()
        for row in rng.sample(rows, min(per_group, len(rows))):
            name = f"{len(samples) + 1:04}"
            image_bytes, sample = to_sample(row, name)
            _save_image(image_bytes, folder / sample.file)
            samples.append(sample)
            if len(samples) == count:
                samples_file.write_text("".join(s.model_dump_json() + "\n" for s in samples))
                return samples
    samples_file.write_text("".join(s.model_dump_json() + "\n" for s in samples))
    return samples


def load_cached(cache_dir: Path) -> list[PublicSample]:
    """Every PublicSample downloaded into cache_dir so far; empty before make eval-data."""
    if not cache_dir.is_dir():
        return []
    samples: list[PublicSample] = []
    for samples_file in sorted(cache_dir.glob(f"*/{SAMPLES_FILE}")):
        samples += _read_samples(samples_file)
    return samples


def cord_text(ground_truth: str) -> str:
    """The receipt's text from a CORD ground_truth JSON string.

    One line per printed row (the words' row_id), top to bottom, words left to right.
    """
    rows: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for line in json.loads(ground_truth)["valid_line"]:
        for word in line["words"]:
            rows[word["row_id"]].append(word)
    ordered = sorted(rows.values(), key=lambda words: min(w["quad"]["y1"] for w in words))
    return "\n".join(
        " ".join(w["text"] for w in sorted(words, key=lambda w: w["quad"]["x1"]))
        for words in ordered
    )


def _cord_sample(row: dict[str, Any], name: str) -> tuple[bytes, PublicSample]:
    sample = PublicSample(
        dataset=DatasetName.CORD,
        file=f"{name}.png",
        category="receipt",
        text=cord_text(row["ground_truth"]),
    )
    return row["image"]["bytes"], sample


def _rvl_cdip_sample(row: dict[str, Any], name: str) -> tuple[bytes, PublicSample]:
    category = RVL_CDIP_LABELS[row["label"]]
    sample = PublicSample(dataset=DatasetName.RVL_CDIP, file=f"{name}.png", category=category)
    return row["image"]["bytes"], sample


def _screen2words_sample(row: dict[str, Any], name: str) -> tuple[bytes, PublicSample]:
    sample = PublicSample(
        dataset=DatasetName.SCREEN2WORDS,
        file=f"{name}.png",
        category="screenshot",
        captions=tuple(row["captions"]),
    )
    return row["image"]["bytes"], sample


def _coco_sample(row: dict[str, Any], name: str) -> tuple[bytes, PublicSample]:
    sample = PublicSample(
        dataset=DatasetName.COCO,
        file=f"{name}.png",
        category="photo",
        captions=tuple(row["answer"]),
    )
    return row["image"]["bytes"], sample


# The columns to read from each dataset, and how a row becomes an image and a PublicSample.
PARSERS: dict[
    DatasetName, tuple[list[str], Callable[[dict[str, Any], str], tuple[bytes, PublicSample]]]
] = {
    DatasetName.CORD: (["image", "ground_truth"], _cord_sample),
    DatasetName.RVL_CDIP: (["image", "label"], _rvl_cdip_sample),
    DatasetName.SCREEN2WORDS: (["image", "captions"], _screen2words_sample),
    DatasetName.COCO: (["image", "answer"], _coco_sample),
}


def _row_groups(fs: HfFileSystem, file: str) -> int:
    with fs.open(file) as handle:
        return int(pq.ParquetFile(handle).metadata.num_row_groups)


def _save_image(image_bytes: bytes, path: Path) -> None:
    """Saved as PNG whatever the dataset stored, so every cached file opens the same way."""
    with Image.open(io.BytesIO(image_bytes)) as image:
        image.save(path, format="PNG")


def _read_samples(samples_file: Path) -> list[PublicSample]:
    lines = samples_file.read_text().splitlines()
    return [PublicSample.model_validate_json(line) for line in lines if line]


def main() -> None:
    """Command line: uv run python -m evals.datasets.public.download [--count 50] [--seed 7]"""
    parser = argparse.ArgumentParser(description="Download public samples for the evals.")
    parser.add_argument("--count", type=int, default=50, help="files per dataset")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--cache", type=Path, default=CACHE_DIR)
    args = parser.parse_args()
    for dataset, source in HF_DATASETS.items():
        samples = download(dataset, args.cache, args.count, args.seed)
        print(f"{len(samples):4} {dataset} from {source.repo_id} ({source.license})")
    print(f"saved in {args.cache}; run make fake-files to mix them in")


if __name__ == "__main__":
    main()
