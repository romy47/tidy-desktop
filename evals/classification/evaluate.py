"""Runs one classifier over the samples and scores what it answered."""

from collections.abc import Sequence
from datetime import datetime

from evals.classification.metrics import accuracy, confusion_matrix, macro_f1, per_class_scores
from evals.classification.types import Classifier, Prediction, RunResults, Sample


def evaluate(
    classifier: Classifier, samples: Sequence[Sample], label: str, started_at: datetime
) -> RunResults:
    """Classify every sample in order, then score the answers against the manifest."""
    predictions = tuple(
        Prediction(sample=sample, predicted=classifier.classify(sample.path)) for sample in samples
    )
    expected = [p.sample.expected for p in predictions]
    predicted = [p.predicted for p in predictions]
    scores = per_class_scores(expected, predicted)
    return RunResults(
        label=label,
        classifier=classifier.name,
        started_at=started_at,
        predictions=predictions,
        accuracy=accuracy(expected, predicted),
        macro_f1=macro_f1(scores),
        per_class=scores,
        confusion={e: dict(row) for e, row in confusion_matrix(expected, predicted).items()},
    )
