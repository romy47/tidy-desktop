from datetime import datetime

import pytest

from evals.datasets.fake_downloads.types import ExpectedLocation, ExpectedPhoto
from evals.extraction.metrics import (
    best_reference_similarity,
    character_error_rate,
    cosine_similarity,
    keyword_recall,
    normalize_text,
    percentile,
    photo_scores,
    rouge_l,
    word_error_rate,
    word_f1,
)
from tidy_desktop.processing_pipeline.core.types import GpsLocation, PhotoMetadata

PHOTO = ExpectedPhoto(
    camera_make="Apple",
    camera_model="iPhone 15",
    taken_at=datetime(2026, 11, 3, 14, 22, 10),
    location=ExpectedLocation(latitude=38.7223, longitude=-9.1393),
)


def metadata(**changes: object) -> PhotoMetadata:
    fields: dict[str, object] = {
        "taken_at": datetime(2026, 11, 3, 14, 22, 10),
        "camera_make": "Apple",
        "camera_model": "iPhone 15",
        "location": GpsLocation(latitude=38.7223, longitude=-9.1393),
        "width": 1600,
        "height": 1200,
    }
    return PhotoMetadata(**{**fields, **changes})  # type: ignore[arg-type]


def test_normalize_text_lowercases_and_squashes_whitespace() -> None:
    assert normalize_text("  Total:\n\n  $4.50\tPAID ") == "total: $4.50 paid"


def test_normalize_text_makes_quotes_and_dashes_plain() -> None:
    assert normalize_text("“Don’t” – stop — now") == '"don\'t" - stop - now'


def test_character_error_rate_is_zero_for_a_perfect_read() -> None:
    assert character_error_rate("Total $4.50", "total   $4.50") == 0.0


def test_character_error_rate_counts_edits_per_expected_character() -> None:
    assert character_error_rate("abcd", "abxd") == pytest.approx(0.25)
    assert character_error_rate("abcd", "abd") == pytest.approx(0.25)
    assert character_error_rate("abcd", "abcde") == pytest.approx(0.25)


def test_character_error_rate_can_pass_one_when_text_is_invented() -> None:
    assert character_error_rate("ab", "abcdef") == pytest.approx(2.0)


def test_character_error_rate_of_nothing_read_is_one() -> None:
    assert character_error_rate("abcd", "") == 1.0


def test_word_error_rate_counts_whole_words() -> None:
    assert word_error_rate("total four fifty paid", "total for fifty paid") == pytest.approx(0.25)


def test_word_f1_ignores_word_order() -> None:
    assert word_f1("sample test data receipt", "receipt sample test data") == 1.0


def test_word_f1_balances_missed_and_extra_words() -> None:
    # 2 of 4 expected words found, 2 of 3 read words right: precision 2/3, recall 1/2.
    assert word_f1("a b c d", "a b x") == pytest.approx(2 * (2 / 3) * (1 / 2) / (2 / 3 + 1 / 2))


def test_word_f1_of_nothing_read_is_zero() -> None:
    assert word_f1("a b", "") == 0.0


def test_photo_scores_all_one_when_everything_matches() -> None:
    assert photo_scores(PHOTO, metadata()) == {
        "taken_at": 1.0,
        "camera_make": 1.0,
        "camera_model": 1.0,
        "location": 1.0,
    }


def test_photo_scores_allow_a_tiny_location_difference() -> None:
    nearby = GpsLocation(latitude=38.72235, longitude=-9.13935)
    assert photo_scores(PHOTO, metadata(location=nearby))["location"] == 1.0


def test_photo_scores_mark_each_wrong_or_missing_field() -> None:
    scores = photo_scores(PHOTO, metadata(camera_model="Pixel 8", location=None))
    assert scores["camera_model"] == 0.0
    assert scores["location"] == 0.0
    assert scores["camera_make"] == 1.0


def test_photo_scores_all_zero_when_nothing_was_read() -> None:
    assert set(photo_scores(PHOTO, None).values()) == {0.0}


def test_keyword_recall_finds_words_and_phrases_ignoring_case() -> None:
    caption = "A Boarding Pass for a flight to Lisbon."
    assert keyword_recall(caption, ["boarding pass", "flight", "hotel"]) == pytest.approx(2 / 3)


def test_keyword_recall_matches_whole_words_only() -> None:
    assert keyword_recall("A receipts folder", ["receipt"]) == 0.0


def test_keyword_recall_is_one_without_keywords() -> None:
    assert keyword_recall("anything", []) == 1.0


def test_rouge_l_is_one_for_an_identical_caption() -> None:
    assert rouge_l("A dog runs on the beach.", ["a dog runs on the beach"]) == 1.0


def test_rouge_l_uses_the_best_reference() -> None:
    references = ["a cat sleeps on a sofa", "a dog runs on the beach"]
    assert rouge_l("a dog runs on the sand", references) == pytest.approx(
        rouge_l("a dog runs on the sand", references[1:])
    )


def test_rouge_l_scores_partial_overlap_between_zero_and_one() -> None:
    assert 0.0 < rouge_l("a brown dog on a beach", ["a dog runs on the beach"]) < 1.0


def test_rouge_l_is_zero_without_references() -> None:
    assert rouge_l("a dog", []) == 0.0


def test_cosine_similarity_of_the_same_direction_is_one() -> None:
    assert cosine_similarity([1.0, 2.0], [2.0, 4.0]) == pytest.approx(1.0)


def test_cosine_similarity_of_unrelated_vectors_is_zero() -> None:
    assert cosine_similarity([1.0, 0.0], [0.0, 3.0]) == pytest.approx(0.0)


def test_best_reference_similarity_uses_the_closest_reference() -> None:
    assert best_reference_similarity([1.0, 0.0], [[0.0, 1.0], [1.0, 0.1]]) == pytest.approx(
        cosine_similarity([1.0, 0.0], [1.0, 0.1])
    )


def test_best_reference_similarity_is_zero_without_references() -> None:
    assert best_reference_similarity([1.0, 0.0], []) == 0.0


def test_percentile_interpolates() -> None:
    values = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert percentile(values, 50) == 30.0
    assert percentile(values, 95) == pytest.approx(48.0)
    assert percentile([7.0], 95) == 7.0
