"""Every database query of the processing queue. It works on the files table's queue columns."""

from datetime import datetime
from typing import Any

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.types import FileStatus


class ProcessingQueueRepository:
    """Reads and writes the queue columns of files rows (status, attempts, claimed_at...).

    Each method is a single statement that commits right away.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def reset_to_new(self, file_id: int) -> None:
        """Set status new and attempts 0, and clear claimed_at, next_attempt_at and last_error."""
        self._update(
            file_id,
            status=FileStatus.NEW,
            attempts=0,
            claimed_at=None,
            next_attempt_at=None,
            last_error=None,
        )

    def claim_next_for_processing(
        self, *, now: datetime, stale_before: datetime
    ) -> FileRecord | None:
        """Mark one claimable row processing and return it, in one UPDATE ... RETURNING.

        Claimable means either:
        - status new, and next_attempt_at is NULL or <= now, or
        - status processing, and claimed_at < stale_before (its worker died).
        The UPDATE sets status processing, claimed_at = now and attempts + 1. Oldest id first.
        Doing the pick and the update in one statement means two workers can never claim the
        same row: SQLite runs one write at a time, and the second one sees the row already taken.
        """
        is_due = and_(
            FileRecord.status == FileStatus.NEW,
            or_(FileRecord.next_attempt_at.is_(None), FileRecord.next_attempt_at <= now),
        )
        is_stuck = and_(
            FileRecord.status == FileStatus.PROCESSING, FileRecord.claimed_at < stale_before
        )
        next_id = (
            select(FileRecord.id)
            .where(or_(is_due, is_stuck))
            .order_by(FileRecord.id)
            .limit(1)
            .scalar_subquery()
        )
        claim = (
            update(FileRecord)
            .where(FileRecord.id == next_id)
            .values(
                status=FileStatus.PROCESSING,
                claimed_at=now,
                attempts=FileRecord.attempts + 1,
            )
            .returning(FileRecord)
        )
        record = self.session.scalars(claim).one_or_none()
        self.session.commit()
        return record

    def fail_stuck_processing(self, *, stale_before: datetime, max_attempts: int) -> int:
        """Mark failed the stuck processing rows that have no attempts left. Returns how many.

        Without this, a file that crashes its worker every time would be reclaimed forever,
        because fail() is never called for it.
        """
        failed_ids = self.session.scalars(
            update(FileRecord)
            .where(
                FileRecord.status == FileStatus.PROCESSING,
                FileRecord.claimed_at < stale_before,
                FileRecord.attempts >= max_attempts,
            )
            .values(
                status=FileStatus.FAILED,
                claimed_at=None,
                last_error="Worker stopped responding on every attempt",
            )
            .returning(FileRecord.id)
        ).all()
        self.session.commit()
        return len(failed_ids)

    # The methods below only change a row that is still held by the given claim: status
    # processing with the same attempts number. Each claim adds 1 to attempts, so a worker whose
    # file was reclaimed by another worker matches no row. They return False in that case.

    def extend_claim(self, file_id: int, *, attempts: int, now: datetime) -> bool:
        """Still working on it: move claimed_at to now, so the claim does not expire."""
        return self._update_claim(file_id, attempts, claimed_at=now)

    def mark_processed(self, file_id: int, *, attempts: int) -> bool:
        """Processing finished: set status processed and clear claimed_at."""
        return self._update_claim(file_id, attempts, status=FileStatus.PROCESSED, claimed_at=None)

    def retry_processing_later(
        self, file_id: int, *, attempts: int, error: str, next_attempt_at: datetime
    ) -> bool:
        """Processing raised: set status new, last_error and next_attempt_at, clear claimed_at."""
        return self._update_claim(
            file_id,
            attempts,
            status=FileStatus.NEW,
            last_error=error,
            next_attempt_at=next_attempt_at,
            claimed_at=None,
        )

    def mark_processing_failed(self, file_id: int, *, attempts: int, error: str) -> bool:
        """Processing gave up: set status failed and last_error, and clear claimed_at."""
        return self._update_claim(
            file_id, attempts, status=FileStatus.FAILED, last_error=error, claimed_at=None
        )

    def _update_claim(self, file_id: int, attempts: int, **values: Any) -> bool:
        """Update the row only if this claim still holds it. True if a row was updated."""
        updated_ids = self.session.scalars(
            update(FileRecord)
            .where(
                FileRecord.id == file_id,
                FileRecord.status == FileStatus.PROCESSING,
                FileRecord.attempts == attempts,
            )
            .values(**values)
            .returning(FileRecord.id)
        ).all()
        self.session.commit()
        return len(updated_ids) == 1

    def _update(self, file_id: int, **values: Any) -> None:
        """One UPDATE ... WHERE id = file_id, committed right away."""
        self.session.execute(update(FileRecord).where(FileRecord.id == file_id).values(**values))
        self.session.commit()
