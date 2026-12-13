"""A stage that does nothing useful, to prove the worker loop end to end before real stages."""

import logging

from tidy_desktop.processing_pipeline.types import StageContext

logger = logging.getLogger(__name__)


class DummyStage:
    """Logs the file and records its size."""

    name = "dummy"

    def run(self, context: StageContext) -> None:
        raise NotImplementedError  # TODO: implement
