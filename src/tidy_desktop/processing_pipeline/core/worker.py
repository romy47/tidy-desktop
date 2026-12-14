"""The loop: claim a job, run the pipeline, then complete or fail it."""

import logging
import threading

from tidy_desktop.processing_pipeline.core.runner import PipelineRunner
from tidy_desktop.processing_queue.types import Job, JobQueue

logger = logging.getLogger(__name__)


class Worker:
    """Processes jobs one at a time. Run several (processes) to process several files at once."""

    def __init__(
        self,
        queue: JobQueue,
        runner: PipelineRunner,
        *,
        poll_interval: float,
        heartbeat_interval: float,
    ) -> None:
        self._queue = queue
        self._runner = runner
        self._poll_interval = poll_interval
        self._heartbeat_interval = heartbeat_interval

    def process_next_job(self) -> bool:
        """Claim and process one job. False when the queue had nothing due."""
        job = self._queue.claim_next()
        if job is None:
            return False
        try:
            self._run_with_heartbeat(job)
        except Exception as error:  # any stage error; Ctrl+C (KeyboardInterrupt) still stops us
            logger.exception("processing failed: %s (attempt %d)", job.path, job.attempts)
            self._queue.fail(job, f"{type(error).__name__}: {error}")
        else:
            self._queue.complete(job)
            logger.info("processed %s", job.path)
        return True

    def _run_with_heartbeat(self, job: Job) -> None:
        """Run the pipeline on the job while a background thread keeps its claim alive."""
        job_finished = threading.Event()
        heartbeat = threading.Thread(
            target=self._keep_claim_alive, args=(job, job_finished), daemon=True
        )
        heartbeat.start()
        try:
            self._runner.run(job)
        finally:
            job_finished.set()
            heartbeat.join()

    def _keep_claim_alive(self, job: Job, job_finished: threading.Event) -> None:
        """Extend the job's claim every heartbeat_interval until the job finishes."""
        while not job_finished.wait(self._heartbeat_interval):
            still_ours = self._queue.extend_claim(job)
            if not still_ours:
                logger.warning("lost claim on %s while processing it", job.path)
                return

    def run(self, stop: threading.Event) -> None:
        """Process jobs until stop is set, waiting poll_interval when the queue is empty."""
        while not stop.is_set():
            had_job = self.process_next_job()
            if not had_job:
                # Queue is empty: sleep before asking again. Returns early if stop is set.
                stop.wait(self._poll_interval)
