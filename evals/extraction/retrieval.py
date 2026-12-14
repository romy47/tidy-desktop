"""The retrieval test: do an engine's captions let a search find the right file?

This is what captions are for later (search and RAG), and it doesn't care how a caption is
worded, only whether its meaning matches what people search for.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence

from evals.extraction.metrics import cosine_similarity
from evals.extraction.types import RetrievalQuery, RetrievalScores, Sample


def build_queries(samples: Sequence[Sample]) -> list[RetrievalQuery]:
    """One query per sample with reference captions (its first reference, only it relevant),
    and one per category among the rest ("boarding pass", every sample of it relevant)."""
    queries = []
    by_category: dict[str, set[str]] = defaultdict(set)
    for sample in samples:
        if sample.reference_captions:
            relevant = frozenset({sample.id})
            queries.append(RetrievalQuery(text=sample.reference_captions[0], relevant=relevant))
        elif sample.category:
            by_category[sample.category].add(sample.id)
    for category, ids in sorted(by_category.items()):
        text = category.replace("_", " ")
        queries.append(RetrievalQuery(text=text, relevant=frozenset(ids)))
    return queries


def rank(query: Sequence[float], captions: Mapping[str, Sequence[float]]) -> list[str]:
    """Sample ids ordered by how similar their caption's embedding is to the query's."""
    return sorted(captions, key=lambda i: cosine_similarity(query, captions[i]), reverse=True)


def retrieval_scores(rankings: Sequence[tuple[list[str], frozenset[str]]]) -> RetrievalScores:
    """recall@1, recall@5 and MRR over (ranked ids, relevant ids) pairs, one per query."""
    first_hits = [_first_hit(ranked, relevant) for ranked, relevant in rankings]
    count = len(first_hits)
    if count == 0:
        return RetrievalScores(queries=0, recall_at_1=0.0, recall_at_5=0.0, mrr=0.0)
    return RetrievalScores(
        queries=count,
        recall_at_1=sum(1 for r in first_hits if r is not None and r <= 1) / count,
        recall_at_5=sum(1 for r in first_hits if r is not None and r <= 5) / count,
        mrr=sum(1 / r for r in first_hits if r is not None) / count,
    )


def _first_hit(ranked: list[str], relevant: frozenset[str]) -> int | None:
    """The 1-based rank of the first relevant id, or None if none was ranked."""
    return next((n for n, i in enumerate(ranked, start=1) if i in relevant), None)
