"""Turns the fake Downloads manifest into Samples: the files to run on, with their right answers."""

import json
from pathlib import Path

from evals.datasets.fake_downloads.types import DatasetName, ManifestEntry
from evals.extraction.types import Sample, Task

IMAGE_FORMATS = frozenset({"png", "jpg", "jpeg", "heic"})
# Datasets whose captions are judged against human references, not a category word.
REFERENCE_CAPTION_DATASETS = frozenset({DatasetName.COCO, DatasetName.SCREEN2WORDS})


def load_samples(folder: Path, manifest: Path) -> list[Sample]:
    """A Sample for every file in folder with something to extract. Duplicates are left out.

    Tasks follow from the file: a text PDF gets pdf_text; a scanned PDF, screenshot or paper
    photo gets ocr (when its text is known) and caption; a camera photo gets exif (when its
    EXIF is known) and caption. Public samples keep their dataset and reference captions, and
    the category becomes the caption keyword.
    """
    entries = [ManifestEntry.model_validate(e) for e in json.loads(manifest.read_text())]
    samples = []
    for entry in entries:
        if entry.duplicate_of is not None or entry.expected is None:
            continue
        tasks = _tasks(entry)
        if not tasks:
            continue
        keywords: tuple[str, ...] = ()
        if entry.dataset not in REFERENCE_CAPTION_DATASETS:
            keywords = (entry.category.replace("_", " "),)
        samples.append(
            Sample(
                id=f"{folder.name}/{entry.path}",
                dataset=entry.dataset,
                path=folder / entry.path,
                file_type=entry.format,
                tasks=tasks,
                category=entry.category,
                expected_text=entry.expected.text,
                expected_photo=entry.expected.photo,
                reference_captions=entry.expected.captions,
                keywords=keywords,
                scan_of=f"{folder.name}/{entry.scan_of}" if entry.scan_of else None,
            )
        )
    return samples


def _tasks(entry: ManifestEntry) -> frozenset[Task]:
    """What can be checked for the entry, given its format and right answers."""
    assert entry.expected is not None
    image_only_pdf = entry.format == "pdf" and (
        entry.scan_of is not None or entry.dataset != DatasetName.FAKE_DOWNLOADS
    )
    if entry.format == "pdf" and not image_only_pdf:
        return frozenset({Task.PDF_TEXT}) if entry.expected.text else frozenset()
    if entry.format not in IMAGE_FORMATS and not image_only_pdf:
        return frozenset()
    tasks = {Task.CAPTION}
    if entry.expected.text:
        tasks.add(Task.OCR)
    if entry.expected.photo:
        tasks.add(Task.EXIF)
    return frozenset(tasks)
