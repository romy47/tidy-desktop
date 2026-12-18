"""The baseline classifiers."""

from pathlib import Path

from evals.classification.classifiers import CLASSIFIERS, AlwaysOther
from tidy_desktop.classification.types import DocumentType


def test_always_other_answers_other(tmp_path: Path) -> None:
    receipt = tmp_path / "Receipt-12345.pdf"
    receipt.write_text("Receipt Total $12.00")
    assert AlwaysOther().classify(receipt) == DocumentType.OTHER
    assert AlwaysOther().classify(tmp_path / "missing.jpg") == DocumentType.OTHER


def test_every_classifier_is_registered_under_its_name() -> None:
    for name, classifier in CLASSIFIERS.items():
        assert classifier.name == name
