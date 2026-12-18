"""Scores for a list of predictions. Written by hand on purpose: no scikit-learn.

expected and predicted are the same length, and item i of each is the same file.
"""

from collections import Counter
from collections.abc import Sequence

from evals.classification.types import ClassScores
from tidy_desktop.classification.types import DocumentType


def accuracy(expected: Sequence[DocumentType], predicted: Sequence[DocumentType]) -> float:
    """Share of files with the right type, from 0 to 1. 0.0 when there are no files."""
    _check_lengths(expected, predicted)
    if not expected:
        return 0.0
    return sum(e == p for e, p in zip(expected, predicted, strict=True)) / len(expected)


def per_class_scores(
    expected: Sequence[DocumentType], predicted: Sequence[DocumentType]
) -> dict[DocumentType, ClassScores]:
    """Precision, recall, F1 and support for every type that appears in either list.

    precision = right answers of this type / times it was predicted
    recall    = right answers of this type / files that really are this type
    f1        = harmonic mean of the two; 0.0 when both are 0 (never divide by zero)

    Types come back in DocumentType order, so reports always list them the same way.
    """
    _check_lengths(expected, predicted)
    true_positives = Counter(e for e, p in zip(expected, predicted, strict=True) if e == p)
    times_predicted = Counter(predicted)
    support = Counter(expected)

    scores = {}
    for label in DocumentType:
        if label not in support and label not in times_predicted:
            continue
        tp = true_positives[label]
        precision = _ratio(tp, times_predicted[label])
        recall = _ratio(tp, support[label])
        f1 = _ratio(2 * precision * recall, precision + recall)
        scores[label] = ClassScores(
            precision=precision, recall=recall, f1=f1, support=support[label]
        )
    return scores


def macro_f1(scores: dict[DocumentType, ClassScores]) -> float:
    """The plain mean of every type's F1, so rare types count as much as common ones."""
    if not scores:
        return 0.0
    return sum(s.f1 for s in scores.values()) / len(scores)


def confusion_matrix(
    expected: Sequence[DocumentType], predicted: Sequence[DocumentType]
) -> dict[DocumentType, Counter[DocumentType]]:
    """For each real type, how often each type was predicted. The diagonal is right answers."""
    _check_lengths(expected, predicted)
    matrix: dict[DocumentType, Counter[DocumentType]] = {}
    for e, p in zip(expected, predicted, strict=True):
        matrix.setdefault(e, Counter())[p] += 1
    return matrix


def _ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def _check_lengths(expected: Sequence[DocumentType], predicted: Sequence[DocumentType]) -> None:
    if len(expected) != len(predicted):
        raise ValueError(f"{len(expected)} expected but {len(predicted)} predicted")
