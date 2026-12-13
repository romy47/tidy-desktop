"""The files table used as a job queue. Decides the retry policy; the repository runs the SQL."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from tidy_desktop.processing_queue.repository import ProcessingQueueRepository
from tidy_desktop.processing_queue.types import Job, JobQueue

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]
Clock = Callable[[], datetime]


def _utcnow() -> datetime:
    return datetime.now(UTC)


def backoff_delay(attempts: int, base: timedelta) -> timedelta:
    """How long to wait before the next try after `attempts` failed tries.

    Doubles each time: base, 2 x base, 4 x base, ... (attempts 1, 2, 3, ...).
    """
    return base * (1 << (attempts - 1))  # 1 << n is 2 to the power n, as an int


class SqliteJobQueue(JobQueue):
    """A JobQueue backed by the files table, through ProcessingQueueRepository.

    Opens a short session per call, so no database lock is held while a worker runs the pipeline.
    The clock is a parameter so tests can control "now" (like Debouncer does).
    """

    def __init__(
        self,
        session_factory: SessionFactory,
        *,
        max_attempts: int,
        visibility_timeout: timedelta,
        backoff_base: timedelta,
        clock: Clock = _utcnow,
    ) -> None:
        self._session_factory = session_factory
        self._max_attempts = max_attempts
        self._visibility_timeout = visibility_timeout
        self._backoff_base = backoff_base
        self._clock = clock

    def enqueue(self, file_id: int) -> None:
        """Put a file back in line, as if it were brand new: no attempts, no error, due now."""
        with self._session_factory() as session:
            repository = ProcessingQueueRepository(session)
            repository.reset_to_new(file_id)

    def claim_next(self) -> Job | None:
        """Take the next file that is due, or None when there is nothing to do."""
        now = self._clock()
        stale_before = now - self._visibility_timeout
        with self._session_factory() as session:
            repository = ProcessingQueueRepository(session)
            gave_up = repository.fail_stuck_processing(
                stale_before=stale_before, max_attempts=self._max_attempts
            )
            if gave_up:
                logger.warning("marked %d stuck file(s) failed: no attempts left", gave_up)
            record = repository.claim_next_for_processing(now=now, stale_before=stale_before)
            if record is None:
                return None
            # Copy what the worker needs while the session is still open.
            return Job(
                file_id=record.id,
                path=record.path,
                folder=record.folder,
                file_type=record.file_type,
                attempts=record.attempts,
            )

    def extend_claim(self, job: Job) -> bool:
        """Push the job's claim expiry forward. False if another worker took the file over."""
        with self._session_factory() as session:
            repository = ProcessingQueueRepository(session)
            return repository.extend_claim(job.file_id, attempts=job.attempts, now=self._clock())

    def complete(self, job: Job) -> None:
        """The pipeline finished this file: mark it processed."""
        with self._session_factory() as session:
            repository = ProcessingQueueRepository(session)
            updated = repository.mark_processed(job.file_id, attempts=job.attempts)
        if not updated:
            logger.warning("lost claim on %s, not marking it processed", job.path)

    def fail(self, job: Job, error: str) -> None:
        """The pipeline raised: try again later, or give up if this was the last attempt."""
        with self._session_factory() as session:
            repository = ProcessingQueueRepository(session)
            if job.attempts >= self._max_attempts:
                updated = repository.mark_processing_failed(
                    job.file_id, attempts=job.attempts, error=error
                )
            else:
                retry_at = self._clock() + backoff_delay(job.attempts, self._backoff_base)
                updated = repository.retry_processing_later(
                    job.file_id, attempts=job.attempts, error=error, next_attempt_at=retry_at
                )
        if not updated:
            logger.warning("lost claim on %s, not recording its failure", job.path)
