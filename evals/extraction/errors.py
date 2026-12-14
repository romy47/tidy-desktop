"""Errors the extraction eval raises."""


class CostLimitError(Exception):
    """A run's estimated cost is over the --max-cost limit, so it never started."""

    def __init__(self, estimated_usd: float, max_usd: float) -> None:
        super().__init__(f"estimated ${estimated_usd:.2f} is over the ${max_usd:.2f} limit")
        self.estimated_usd = estimated_usd
        self.max_usd = max_usd
