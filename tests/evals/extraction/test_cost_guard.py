from pathlib import Path

import pytest

from evals.datasets.fake_downloads.types import DatasetName
from evals.extraction.cost_guard import CostGuard
from evals.extraction.engines import ENGINES
from evals.extraction.errors import CostLimitError
from evals.extraction.types import CostEstimate, EngineName, Sample, Task


def sample(n: int, tasks: frozenset[Task]) -> Sample:
    return Sample(
        id=f"s{n}", dataset=DatasetName.CORD, path=Path(f"{n}.jpg"), file_type="jpg", tasks=tasks
    )


IMAGES = [sample(n, frozenset({Task.OCR, Task.CAPTION})) for n in range(10)]


def test_free_engines_cost_nothing() -> None:
    engines = [ENGINES[EngineName.TESSERACT], ENGINES[EngineName.GEMMA4]]
    estimate = CostGuard(max_cost_usd=0.5).estimate(engines, IMAGES)
    assert estimate.total_usd == 0.0


def test_paid_engines_cost_more_with_more_samples() -> None:
    guard = CostGuard(max_cost_usd=0.5)
    haiku = [ENGINES[EngineName.HAIKU]]
    small, large = guard.estimate(haiku, IMAGES[:2]), guard.estimate(haiku, IMAGES)
    assert 0.0 < small.total_usd < large.total_usd
    assert large.by_engine == {EngineName.HAIKU: large.total_usd}


def test_samples_without_llm_tasks_cost_nothing() -> None:
    pdfs = [sample(n, frozenset({Task.PDF_TEXT})) for n in range(10)]
    estimate = CostGuard(max_cost_usd=0.5).estimate([ENGINES[EngineName.HAIKU]], pdfs)
    assert estimate.total_usd == 0.0


def test_check_passes_under_the_limit() -> None:
    CostGuard(max_cost_usd=0.5).check(CostEstimate(by_engine={}, total_usd=0.49))


def test_check_refuses_over_the_limit() -> None:
    with pytest.raises(CostLimitError) as error:
        CostGuard(max_cost_usd=0.5).check(
            CostEstimate(by_engine={EngineName.HAIKU: 0.51}, total_usd=0.51)
        )
    assert error.value.estimated_usd == 0.51
