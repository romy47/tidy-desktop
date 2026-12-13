"""Runs one job through every stage, in order."""

from collections.abc import Sequence

from tidy_desktop.processing_pipeline.types import Stage, StageContext
from tidy_desktop.processing_queue.types import Job


class PipelineRunner:
    """Knows the stages, knows nothing about the queue or the database."""

    def __init__(self, stages: Sequence[Stage]) -> None:
        self._stages = list(stages)

    def run(self, job: Job) -> StageContext:
        """Run every stage on the job, in order. Stage errors are not caught here."""
        raise NotImplementedError  # TODO: implement
