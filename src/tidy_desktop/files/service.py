from pathlib import PurePath

from tidy_desktop.files.errors import FileAlreadyExistsError
from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.repository import FilesRepository
from tidy_desktop.files.schemas import File, FileCreate
from tidy_desktop.files.types import FileStatus, SyncOutcome


def file_type_of(path: str) -> str | None:
    """'/a/Report.PDF' -> 'pdf'. None when the name has no extension."""
    suffix = PurePath(path).suffix
    return suffix[1:].lower() if suffix else None


class FilesService:
    """Decides what happens to file records. All queries go through FilesRepository."""

    def __init__(self, repository: FilesRepository) -> None:
        self.repository = repository

    def add(self, data: FileCreate) -> File:
        record = FileRecord(
            path=data.path,
            folder=data.folder or str(PurePath(data.path).parent),
            hash=data.hash,
            size=data.size,
            file_type=file_type_of(data.path),
        )
        return File.model_validate(self.repository.insert(record))

    def list_all(self) -> list[File]:
        return [File.model_validate(record) for record in self.repository.list_all()]

    def get(self, file_id: int) -> File | None:
        record = self.repository.get(file_id)
        return File.model_validate(record) if record else None

    def sync_file(self, *, path: str, folder: str, hash: str, size: int) -> SyncOutcome:
        """Make the files table match the file the watcher found on disk at path.

        Deduplicating by hash: a file whose content we already have gets a row (so we know
        where every copy lives) but is marked "duplicate" and never queued for processing.
        """
        # Two events for one file can run this at the same moment: both look up the path, find
        # nothing, and both insert. The second insert fails because the path is taken. That
        # lookup is stale, so we go round once more: now we find the row and update it instead.
        for attempt in range(2):
            try:
                is_duplicate = self.repository.hash_exists_elsewhere(hash, except_path=path)
                status = FileStatus.DUPLICATE if is_duplicate else FileStatus.NEW
                # The file already stored for this same path, or None if the path is new.
                existing_file = self.repository.get_by_path(path)

                if existing_file is None:
                    # New file/path (either copy or genuinely new)
                    self.repository.insert(
                        FileRecord(
                            path=path,
                            folder=folder,
                            hash=hash,
                            size=size,
                            file_type=file_type_of(path),
                            status=status,
                        )
                    )
                    return SyncOutcome.DUPLICATE if is_duplicate else SyncOutcome.CREATED
                elif existing_file.hash == hash:
                    # Same name/path and same content: nothing to do
                    return SyncOutcome.UNCHANGED
                else:
                    # Same name/path but content updated
                    existing_file.hash = hash
                    existing_file.size = size
                    existing_file.folder = folder
                    existing_file.status = status
                    existing_file.attempts = 0
                    existing_file.last_error = None
                    self.repository.save(existing_file)
                    return SyncOutcome.CHANGED
            except FileAlreadyExistsError:
                # insert fails because of concurrent insert for the same path
                if attempt == 0:
                    # Retry once more
                    continue
                else:
                    raise
        raise AssertionError("File sync failed unexpectedly")

    def sync_moved_file(self, *, src_path: str, dest_path: str, folder: str) -> bool:
        """Make the files table follow a file that was moved or renamed on disk.

        False if src_path is unknown or dest_path already has a row; the caller then records
        dest_path as a new file.
        """
        # The file already stored under the old path, or None if we never recorded it.
        existing_file = self.repository.get_by_path(src_path)
        if existing_file is None:
            return False
        existing_file.path = dest_path
        existing_file.folder = folder
        existing_file.file_type = file_type_of(dest_path)
        try:
            self.repository.save(existing_file)
        except FileAlreadyExistsError:
            return False
        return True
