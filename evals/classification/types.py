"""Types shared by the classification eval: what it scores, and what it measured."""

from datetime import datetime
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from evals.datasets.fake_downloads.types import DatasetName
from tidy_desktop.classification.types import DocumentType


class Classifier(Protocol):
    """Anything that can name a file's type. It sees only the file, never the answer."""

    @property
    def name(self) -> str:
        """Shown in the report, e.g. "always_other" or "rules"."""
        ...

    def classify(self, path: Path) -> DocumentType:
        """The type this classifier thinks the file at path is."""
        ...


class Sample(BaseModel):
    """One file to classify and its right answer, read from the manifest."""

    model_config = ConfigDict(frozen=True)

    path: Path
    expected: DocumentType
    dataset: DatasetName
    category: str  # the generator category, handy when reading the failures


class Prediction(BaseModel):
    """What a classifier answered for one sample."""

    model_config = ConfigDict(frozen=True)

    sample: Sample
    predicted: DocumentType

    @property
    def correct(self) -> bool:
        return self.predicted == self.sample.expected


class ClassScores(BaseModel):
    """Precision, recall and F1 for one type. support is how many samples really have it."""

    model_config = ConfigDict(frozen=True)

    precision: float
    recall: float
    f1: float
    support: int


class RunResults(BaseModel):
    """Everything one eval run measured, saved as JSON so runs can be compared later.

    The scores are stored next to the predictions, so a saved run reads on its own,
    even after the metrics code changes.
    """

    model_config = ConfigDict(frozen=True)

    label: str
    classifier: str
    started_at: datetime
    predictions: tuple[Prediction, ...]
    accuracy: float
    macro_f1: float
    per_class: dict[DocumentType, ClassScores]
    confusion: dict[DocumentType, dict[DocumentType, int]]  # expected -> predicted -> count
