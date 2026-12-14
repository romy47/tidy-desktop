"""Stops a run before it starts if paid model calls could cost more than allowed."""

from collections.abc import Sequence

from evals.extraction.errors import CostLimitError
from evals.extraction.types import CostEstimate, EngineSpec, Sample, Task
from tidy_desktop.llm.clients.pricing import cost_usd

# Rough per-call token counts for the estimate. They err high, so the estimate does too.
INPUT_TOKENS_PER_PAGE = 1600  # one page image at 1600 px plus the prompt
OUTPUT_TOKENS_PER_TASK = {Task.OCR: 800, Task.CAPTION: 100}


class CostGuard:
    """Estimates what the paid engines in a run will cost, and refuses runs over max_cost_usd."""

    def __init__(self, max_cost_usd: float) -> None:
        self.max_cost_usd = max_cost_usd

    def estimate(
        self,
        engines: Sequence[EngineSpec],
        samples: Sequence[Sample],
    ) -> CostEstimate:
        """Expected spend per paid engine for the tasks each sample needs. Free engines cost 0.

        A model with no price counts as free, which only happens for local models.
        """
        by_engine = {}
        for engine in engines:
            if not engine.is_paid or engine.model is None:
                continue
            total = 0.0
            for sample in samples:
                for task in sample.tasks & engine.tasks:
                    output_tokens = OUTPUT_TOKENS_PER_TASK.get(task, 0)
                    total += cost_usd(engine.model, INPUT_TOKENS_PER_PAGE, output_tokens) or 0.0
            by_engine[engine.name] = total
        return CostEstimate(by_engine=by_engine, total_usd=sum(by_engine.values()))

    def check(self, estimate: CostEstimate) -> None:
        """Raises CostLimitError when the estimate is over max_cost_usd."""
        if estimate.total_usd > self.max_cost_usd:
            raise CostLimitError(estimate.total_usd, self.max_cost_usd)
