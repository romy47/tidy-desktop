"""Runs one job through every stage, in order."""

import logging
from collections.abc import Sequence
from pathlib import Path

from tidy_desktop.processing_pipeline.core.types import Stage, StageContext
from tidy_desktop.processing_queue.types import Job

logger = logging.getLogger(__name__)


class PipelineRunner:
    """Knows the stages, knows nothing about the queue or the database."""

    def __init__(self, stages: Sequence[Stage]) -> None:
        self._stages = list(stages)

    def run(self, job: Job) -> StageContext:
        """Run every stage on the job, in order. Stage errors are not caught here."""
        context = StageContext(job=job, path=Path(job.path))
        for stage in self._stages:
            logger.debug("running %s on %s", stage.name, job.path)
            stage.run(context)
        return context
