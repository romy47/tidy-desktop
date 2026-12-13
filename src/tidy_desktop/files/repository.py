"""Every database query of the files feature: the service decides, the repository runs SQL."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tidy_desktop.files.errors import FileAlreadyExistsError
from tidy_desktop.files.models import FileRecord


class FilesRepository:
    """Reads and writes FileRecord rows through one Session.

    Each write commits right away, so a method call is one complete transaction.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, file_id: int) -> FileRecord | None:
        return self.session.get(FileRecord, file_id)

    def get_by_path(self, path: str) -> FileRecord | None:
        return self.session.scalar(select(FileRecord).where(FileRecord.path == path))

    def list_all(self) -> list[FileRecord]:
        return list(self.session.scalars(select(FileRecord).order_by(FileRecord.id)))

    def hash_exists_elsewhere(self, hash: str, *, except_path: str) -> bool:
        """True if a row with a different path already has this content."""
        query = select(FileRecord.id).where(FileRecord.hash == hash, FileRecord.path != except_path)
        return self.session.scalar(query.limit(1)) is not None

    def insert(self, record: FileRecord) -> FileRecord:
        """Save a new row. Raises FileAlreadyExistsError if its path is taken."""
        self.session.add(record)
        self._commit(record.path)
        return record

    def save(self, record: FileRecord) -> FileRecord:
        """Write the changes made to a row loaded from this repository.

        SQLAlchemy tracks which attributes changed and updates only those. Raises
        FileAlreadyExistsError if the new path is taken; the row is then back to its old values.
        """
        self._commit(record.path)
        return record

    def _commit(self, path: str) -> None:
        try:
            self.session.commit()
        except IntegrityError as error:  # the UNIQUE constraint on path
            self.session.rollback()
            raise FileAlreadyExistsError(path) from error
