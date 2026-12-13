"""The loop: claim a job, run the pipeline, then complete or fail it."""

import logging
import threading

from tidy_desktop.processing_pipeline.runner import PipelineRunner
from tidy_desktop.processing_queue.types import JobQueue

logger = logging.getLogger(__name__)


class Worker:
    """Processes jobs one at a time. Run several (processes) to process several files at once."""

    def __init__(self, queue: JobQueue, runner: PipelineRunner, poll_interval: float) -> None:
        self._queue = queue
        self._runner = runner
        self._poll_interval = poll_interval

    def run_once(self) -> bool:
        """Claim and process one job. False when the queue had nothing due."""
        raise NotImplementedError  # TODO: implement

    def run(self, stop: threading.Event) -> None:
        """Process jobs until stop is set, waiting poll_interval when the queue is empty."""
        raise NotImplementedError  # TODO: implement
