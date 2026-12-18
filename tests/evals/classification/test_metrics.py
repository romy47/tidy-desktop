"""Check each metric on lists small enough to work out on paper first."""

import pytest

from evals.classification.metrics import (
    accuracy,
    confusion_matrix,
    macro_f1,
    per_class_scores,
)
from evals.classification.types import ClassScores
from tidy_desktop.classification.types import DocumentType

REC, INV, OTH = DocumentType.RECEIPT, DocumentType.INVOICE, DocumentType.OTHER

# 6 files over 3 types. By hand:
#   receipt: 2 right, predicted 3 times, really 3  -> precision 2/3, recall 2/3
#   invoice: 1 right, predicted 1 time,  really 2  -> precision 1,   recall 1/2
#   other:   1 right, predicted 2 times, really 1  -> precision 1/2, recall 1
EXPECTED = [REC, REC, REC, INV, INV, OTH]
PREDICTED = [REC, REC, OTH, INV, REC, OTH]


def test_accuracy_counts_right_answers() -> None:
    assert accuracy([REC, REC, INV, OTH], [REC, REC, INV, REC]) == 0.75
    assert accuracy([], []) == 0.0


def test_per_class_scores_match_hand_counts() -> None:
    scores = per_class_scores(EXPECTED, PREDICTED)
    assert scores[REC].precision == pytest.approx(2 / 3)
    assert scores[REC].recall == pytest.approx(2 / 3)
    assert scores[REC].support == 3
    assert scores[INV].precision == 1.0
    assert scores[INV].recall == 0.5
    assert scores[INV].f1 == pytest.approx(2 / 3)  # 2 * 1 * 0.5 / 1.5
    assert scores[OTH].precision == 0.5
    assert scores[OTH].recall == 1.0
    assert list(scores) == [REC, INV, OTH]  # DocumentType order, not order of appearance


def test_f1_is_zero_when_a_type_is_never_predicted() -> None:
    scores = per_class_scores([REC, INV], [OTH, OTH])
    assert scores[REC] == ClassScores(precision=0.0, recall=0.0, f1=0.0, support=1)


def test_types_in_neither_list_are_left_out() -> None:
    assert set(per_class_scores([REC], [REC])) == {REC}


def test_macro_f1_weighs_rare_types_equally() -> None:
    scores = {
        REC: ClassScores(precision=1, recall=1, f1=1.0, support=99),
        INV: ClassScores(precision=0, recall=0, f1=0.0, support=1),
    }
    assert macro_f1(scores) == 0.5
    assert macro_f1({}) == 0.0


def test_confusion_matrix_diagonal_is_right_answers() -> None:
    matrix = confusion_matrix(EXPECTED, PREDICTED)
    assert matrix[REC][REC] == 2
    assert matrix[REC][OTH] == 1
    assert matrix[INV][REC] == 1
    assert matrix[OTH][OTH] == 1
    assert sum(sum(row.values()) for row in matrix.values()) == len(EXPECTED)


def test_lists_of_different_lengths_are_refused() -> None:
    with pytest.raises(ValueError, match="2 expected but 1 predicted"):
        accuracy([REC, INV], [REC])


def test_always_other_baseline_shows_why_accuracy_misleads() -> None:
    """9 of 10 files are "other": 0.9 accuracy, yet the receipt is never found."""
    expected = [OTH] * 9 + [REC]
    predicted = [OTH] * 10
    assert accuracy(expected, predicted) == 0.9
    assert macro_f1(per_class_scores(expected, predicted)) == pytest.approx(0.947 / 2, abs=1e-3)
