from pathlib import Path

import pytest

from evals.datasets.fake_downloads.types import DatasetName
from evals.extraction.retrieval import build_queries, rank, retrieval_scores
from evals.extraction.types import RetrievalQuery, Sample, Task


def sample(sample_id: str, category: str, references: tuple[str, ...] = ()) -> Sample:
    return Sample(
        id=sample_id,
        dataset=DatasetName.COCO if references else DatasetName.FAKE_DOWNLOADS,
        path=Path(sample_id),
        file_type="jpg",
        tasks=frozenset({Task.CAPTION}),
        category=category,
        reference_captions=references,
    )


def test_queries_come_from_reference_captions_and_categories() -> None:
    samples = [
        sample("coco/1", "photo", ("a dog on a beach", "a brown dog")),
        sample("fake/pass-1.png", "boarding_pass"),
        sample("fake/pass-2.pdf", "boarding_pass"),
        sample("fake/receipt.jpg", "receipt"),
    ]
    assert set(build_queries(samples)) == {
        RetrievalQuery(text="a dog on a beach", relevant=frozenset({"coco/1"})),
        RetrievalQuery(
            text="boarding pass", relevant=frozenset({"fake/pass-1.png", "fake/pass-2.pdf"})
        ),
        RetrievalQuery(text="receipt", relevant=frozenset({"fake/receipt.jpg"})),
    }


def test_rank_orders_by_similarity() -> None:
    captions = {"far": [0.0, 1.0], "near": [1.0, 0.1], "middle": [1.0, 1.0]}
    assert rank([1.0, 0.0], captions) == ["near", "middle", "far"]


def test_retrieval_scores() -> None:
    rankings = [
        (["a", "b", "c"], frozenset({"a"})),  # first: rank 1
        (["b", "a", "c"], frozenset({"a"})),  # second: rank 2
        (["b", "c", "d", "e", "f", "a"], frozenset({"a"})),  # sixth: outside the top 5
    ]
    scores = retrieval_scores(rankings)
    assert scores.queries == 3
    assert scores.recall_at_1 == pytest.approx(1 / 3)
    assert scores.recall_at_5 == pytest.approx(2 / 3)
    assert scores.mrr == pytest.approx((1 + 1 / 2 + 1 / 6) / 3)


def test_retrieval_scores_count_the_first_relevant_file() -> None:
    scores = retrieval_scores([(["x", "b", "a"], frozenset({"a", "b"}))])
    assert scores.mrr == pytest.approx(1 / 2)
