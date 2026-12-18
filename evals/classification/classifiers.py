"""Classifiers the eval can run. Real ones live in src; this file holds baselines."""

from pathlib import Path

from evals.classification.types import Classifier
from tidy_desktop.classification.types import DocumentType


class AlwaysOther:
    """The baseline: calls every file "other". Every later classifier has to beat it.

    Its accuracy is just the share of "other" files, and its macro F1 is near 0. That gap
    is why accuracy alone is not enough when the types are imbalanced.
    """

    name = "always_other"

    def classify(self, path: Path) -> DocumentType:
        """Always DocumentType.OTHER, whatever the file is."""
        return DocumentType.OTHER


# Picked by name on the command line. feat/rules-classifier adds "rules" here.
CLASSIFIERS: dict[str, Classifier] = {"always_other": AlwaysOther()}
