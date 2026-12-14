"""Scores for one extraction against its right answer. Lower is better for error rates.

CER and WER come from jiwer and ROUGE-L from rouge-score, the libraries these metrics are
usually reported with.
"""

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

import jiwer
from rouge_score.rouge_scorer import RougeScorer

from evals.datasets.fake_downloads.types import ExpectedPhoto
from tidy_desktop.processing_pipeline.core.types import PhotoMetadata

LOCATION_TOLERANCE_DEGREES = 1e-4  # about 11 m, far below what grouping photos by place needs
PLAIN_PUNCTUATION = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-"})
ROUGE = RougeScorer(["rougeL"], use_stemmer=True)


def normalize_text(text: str) -> str:
    """Text as compared: lowercase, curly quotes and dashes made plain, whitespace runs as one."""
    plain = unicodedata.normalize("NFKC", text).translate(PLAIN_PUNCTUATION)
    return " ".join(plain.lower().split())


def character_error_rate(expected: str, actual: str) -> float:
    """Character edits (insert, delete, replace) to turn actual into expected, per expected char.

    0.0 is perfect; it can go above 1.0 when actual adds a lot. Both are normalized first.
    """
    expected, actual = normalize_text(expected), normalize_text(actual)
    if not expected:
        return 0.0 if not actual else 1.0
    return float(jiwer.cer(expected, actual))


def word_error_rate(expected: str, actual: str) -> float:
    """Like character_error_rate, counted in words."""
    expected, actual = normalize_text(expected), normalize_text(actual)
    if not expected:
        return 0.0 if not actual else 1.0
    return float(jiwer.wer(expected, actual))


def word_f1(expected: str, actual: str) -> float:
    """F1 of the words found, ignoring their order. 1.0 is perfect.

    Fairer than the error rates when an engine reads the right words in another order,
    e.g. a watermark first instead of last.
    """
    expected_words = Counter(normalize_text(expected).split())
    actual_words = Counter(normalize_text(actual).split())
    found = sum((expected_words & actual_words).values())
    if found == 0:
        return 0.0
    precision = found / sum(actual_words.values())
    recall = found / sum(expected_words.values())
    return 2 * precision * recall / (precision + recall)


def photo_scores(expected: ExpectedPhoto, actual: PhotoMetadata | None) -> dict[str, float]:
    """1.0 or 0.0 per field: taken_at, camera_make, camera_model and location (within tolerance)."""
    if actual is None:
        return {"taken_at": 0.0, "camera_make": 0.0, "camera_model": 0.0, "location": 0.0}
    location_matches = actual.location is not None and (
        abs(actual.location.latitude - expected.location.latitude) <= LOCATION_TOLERANCE_DEGREES
        and abs(actual.location.longitude - expected.location.longitude)
        <= LOCATION_TOLERANCE_DEGREES
    )
    return {
        "taken_at": float(actual.taken_at == expected.taken_at),
        "camera_make": float(actual.camera_make == expected.camera_make),
        "camera_model": float(actual.camera_model == expected.camera_model),
        "location": float(location_matches),
    }


def keyword_recall(text: str, keywords: Sequence[str]) -> float:
    """Share of keywords (words or short phrases) found in text as whole words, ignoring case.

    1.0 when there are no keywords.
    """
    if not keywords:
        return 1.0
    text = normalize_text(text)
    found = [k for k in keywords if re.search(rf"\b{re.escape(normalize_text(k))}\b", text)]
    return len(found) / len(keywords)


def rouge_l(candidate: str, references: Sequence[str]) -> float:
    """ROUGE-L F1 of candidate against its best-matching reference caption, 0.0 to 1.0.

    Based on the longest run of words both share in order (rouge-score, with stemming).
    Free and local; 0.0 when there are no references.
    """
    candidate = normalize_text(candidate)
    scores = [ROUGE.score(normalize_text(r), candidate)["rougeL"].fmeasure for r in references]
    return max(scores, default=0.0)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine of the angle between two vectors: 1.0 same direction, 0.0 unrelated."""
    norms = math.hypot(*a) * math.hypot(*b)
    if norms == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True)) / norms


def best_reference_similarity(
    caption: Sequence[float], references: Sequence[Sequence[float]]
) -> float:
    """Cosine similarity of a caption's embedding to its closest reference caption's.

    Unlike ROUGE-L it rewards the same meaning in other words, e.g. "coffee shop bill for a
    latte" against "a receipt from a cafe". 0.0 when there are no references.
    """
    return max((cosine_similarity(caption, r) for r in references), default=0.0)


def percentile(values: Sequence[float], percent: float) -> float:
    """The value below which percent of values fall, interpolated, e.g. percent=95 for p95."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    below = math.floor(position)
    above = min(below + 1, len(ordered) - 1)
    return ordered[below] + (ordered[above] - ordered[below]) * (position - below)
