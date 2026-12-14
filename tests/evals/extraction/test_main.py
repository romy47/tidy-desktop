import argparse
from pathlib import Path

import pytest

from evals.datasets.fake_downloads.types import DatasetName
from evals.extraction.__main__ import build_parser, parse_engines, select_samples
from evals.extraction.engines import DEFAULT_ENGINES
from evals.extraction.types import EngineName, Sample, Task


def test_parse_engines_reads_a_comma_separated_list() -> None:
    assert parse_engines("tesseract, gemma4,tesseract") == (
        EngineName.TESSERACT,
        EngineName.GEMMA4,
    )


def test_parse_engines_names_the_valid_ones_when_one_is_unknown() -> None:
    with pytest.raises(argparse.ArgumentTypeError, match="tesseract"):
        parse_engines("tesseract,gpt")


def test_defaults_run_only_free_engines_under_a_cost_limit() -> None:
    args = build_parser().parse_args([])
    assert args.engines == DEFAULT_ENGINES
    assert EngineName.HAIKU not in args.engines
    assert args.max_cost == 0.50


def sample(
    sample_id: str,
    dataset: DatasetName,
    scan_of: str | None = None,
    tasks: frozenset[Task] = frozenset({Task.OCR}),
) -> Sample:
    return Sample(
        id=sample_id,
        dataset=dataset,
        path=Path(sample_id),
        file_type="pdf",
        tasks=tasks,
        scan_of=scan_of,
    )


def test_select_samples_caps_each_dataset_and_keeps_scans_with_their_original() -> None:
    fake = [sample(f"fake/{n}.pdf", DatasetName.FAKE_DOWNLOADS) for n in range(5)]
    scan = sample("fake/3_scanned.pdf", DatasetName.FAKE_DOWNLOADS, scan_of="fake/3.pdf")
    coco = [sample(f"coco/{n}", DatasetName.COCO) for n in range(5)]
    selected = select_samples([*fake, scan, *coco], max_files=3)
    assert [s.id for s in selected] == [
        "fake/0.pdf",
        "fake/3.pdf",
        "fake/3_scanned.pdf",
        "coco/0",
        "coco/1",
        "coco/2",
    ]


def test_select_samples_gives_every_mix_of_tasks_a_turn() -> None:
    documents = [sample(f"fake/{n}.pdf", DatasetName.FAKE_DOWNLOADS) for n in range(5)]
    photos = [
        sample(f"fake/{n}.jpg", DatasetName.FAKE_DOWNLOADS, tasks=frozenset({Task.EXIF}))
        for n in range(2)
    ]
    selected = select_samples([*documents, *photos], max_files=4)
    assert {s.id for s in selected} == {"fake/0.pdf", "fake/1.pdf", "fake/0.jpg", "fake/1.jpg"}
