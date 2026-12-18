"""Reads the fake Downloads manifest as classification samples."""

import json
from pathlib import Path

from evals.classification.types import Sample
from evals.datasets.fake_downloads.types import ManifestEntry


def load_samples(root: Path, manifest: Path) -> list[Sample]:
    """One sample per file in the manifest, with its path under root.

    Skips folders (paths ending in "/"), exact duplicates (the same bytes as a file already
    counted, so they would only weigh it twice) and entries with no doc_type, e.g. a manifest
    made before doc_type existed.
    """
    entries = [ManifestEntry.model_validate(e) for e in json.loads(manifest.read_text())]
    return [
        Sample(
            path=root / entry.path,
            expected=entry.doc_type,
            dataset=entry.dataset,
            category=entry.category,
        )
        for entry in entries
        if entry.doc_type is not None
        and not entry.path.endswith("/")
        and entry.duplicate_of is None
    ]
