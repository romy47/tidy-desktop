from datetime import UTC, datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from tidy_desktop.db import Base
from tidy_desktop.files.types import FileStatus

# Schemas for SQLAlchemy migrations.
# Make sure to run migrations after changing these schemas.


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FileRecord(Base):
    """One row per file we know about. This table doubles as the processing queue."""

    __tablename__ = "files"

    id: Mapped[int] = mapped_column(primary_key=True)
    path: Mapped[str] = mapped_column(String, unique=True)
    # The watched folder this file was found in, e.g. /Users/me/Downloads (not its parent folder).
    folder: Mapped[str] = mapped_column(String, index=True)
    hash: Mapped[str] = mapped_column(String(64), index=True)
    size: Mapped[int]
    # Lowercase extension without the dot ("pdf"), or None for files like "Makefile".
    file_type: Mapped[str | None] = mapped_column(String(32))

    # Queue fields. Plain strings rather than a database enum, so new states need no migration.
    status: Mapped[str] = mapped_column(
        String(20), index=True, default=FileStatus.NEW, server_default=FileStatus.NEW
    )
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    last_error: Mapped[str | None]
    # When a worker claimed this row. A processing row claimed too long ago is treated as stuck
    # (its worker probably crashed) and can be claimed again: the visibility timeout.
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A retried row waits until this time before it can be claimed again (the backoff).
    # None means "due now".
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
