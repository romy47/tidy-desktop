"""A stage that does nothing useful, to prove the worker loop end to end before real stages."""

import logging

from tidy_desktop.processing_pipeline.types import Stage, StageContext

logger = logging.getLogger(__name__)


class DummyStage(Stage):
    """Logs the file and records its size."""

    name = "dummy"

    def run(self, context: StageContext) -> None:
        size = context.path.stat().st_size
        logger.info("dummy stage: %s (%d bytes)", context.path, size)
        context.results[self.name] = size
