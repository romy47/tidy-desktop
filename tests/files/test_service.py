import hashlib
from datetime import UTC

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from tidy_desktop.files.errors import FileAlreadyExistsError
from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.repository import FilesRepository
from tidy_desktop.files.schemas import FileCreate
from tidy_desktop.files.service import FilesService
from tidy_desktop.files.types import SyncOutcome


def files_service(session: Session) -> FilesService:
    return FilesService(FilesRepository(session))


def make_file(path: str = "/Users/me/Desktop/notes.txt", content: bytes = b"hello") -> FileCreate:
    return FileCreate(path=path, hash=hashlib.sha256(content).hexdigest(), size=len(content))


def test_add_stores_file_and_returns_it(session: Session) -> None:
    data = make_file()

    result = files_service(session).add(data)

    assert result.id is not None
    assert (result.path, result.hash, result.size) == (data.path, data.hash, data.size)
    assert result.created_at.tzinfo == UTC


def test_add_rejects_duplicate_path(session: Session) -> None:
    service = files_service(session)
    service.add(make_file())

    with pytest.raises(FileAlreadyExistsError):
        service.add(make_file(content=b"different content, same path"))


def test_list_all_returns_files_in_insert_order(session: Session) -> None:
    service = files_service(session)
    first = service.add(make_file("/a.txt"))
    second = service.add(make_file("/b.txt"))

    assert service.list_all() == [first, second]


def test_list_all_is_empty_with_no_files(session: Session) -> None:
    assert files_service(session).list_all() == []


def test_get_returns_file(session: Session) -> None:
    service = files_service(session)
    added = service.add(make_file())

    assert service.get(added.id) == added


def test_get_returns_none_for_unknown_id(session: Session) -> None:
    assert files_service(session).get(999) is None


# sync_file and sync_moved_file, used by the watcher


def sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sync(service: FilesService, path: str, content: bytes) -> SyncOutcome:
    return service.sync_file(path=path, folder="/w", hash=sha(content), size=len(content))


def test_sync_file_creates_a_new_row(session: Session) -> None:
    service = files_service(session)

    assert sync(service, "/w/a.PDF", b"a") == SyncOutcome.CREATED

    [file] = service.list_all()
    assert (file.folder, file.file_type, file.status, file.attempts) == ("/w", "pdf", "new", 0)


def test_sync_file_with_same_content_does_nothing(session: Session) -> None:
    service = files_service(session)
    sync(service, "/w/a.pdf", b"a")

    assert sync(service, "/w/a.pdf", b"a") == SyncOutcome.UNCHANGED
    assert len(service.list_all()) == 1


def test_sync_file_marks_known_content_as_duplicate(session: Session) -> None:
    service = files_service(session)
    sync(service, "/w/a.pdf", b"a")

    assert sync(service, "/w/copy.pdf", b"a") == SyncOutcome.DUPLICATE
    assert [f.status for f in service.list_all()] == ["new", "duplicate"]


def test_sync_file_requeues_changed_content(session: Session) -> None:
    service = files_service(session)
    sync(service, "/w/a.txt", b"v1")
    record = session.scalars(select(FileRecord)).one()
    record.status, record.attempts, record.last_error = "failed", 3, "boom"
    session.commit()

    assert sync(service, "/w/a.txt", b"version 2") == SyncOutcome.CHANGED

    [file] = service.list_all()
    assert (file.hash, file.size) == (sha(b"version 2"), len(b"version 2"))
    assert (file.status, file.attempts, file.last_error) == ("new", 0, None)


def test_sync_moved_file_updates_path(session: Session) -> None:
    service = files_service(session)
    sync(service, "/w/a.pdf", b"a")

    assert service.sync_moved_file(src_path="/w/a.pdf", dest_path="/d/b.txt", folder="/d")

    [file] = service.list_all()
    assert (file.path, file.folder, file.file_type) == ("/d/b.txt", "/d", "txt")


def test_sync_moved_file_returns_false_for_unknown_or_taken_paths(session: Session) -> None:
    service = files_service(session)
    sync(service, "/w/a.pdf", b"a")
    sync(service, "/w/b.pdf", b"b")

    assert not service.sync_moved_file(src_path="/w/nope.pdf", dest_path="/w/c.pdf", folder="/w")
    assert not service.sync_moved_file(src_path="/w/a.pdf", dest_path="/w/b.pdf", folder="/w")


def test_add_fills_folder_and_type_from_the_path(session: Session) -> None:
    file = files_service(session).add(make_file("/Users/me/Desktop/notes.TXT"))

    assert (file.folder, file.file_type, file.status) == ("/Users/me/Desktop", "txt", "new")


class LaggingRepository(FilesRepository):
    """Misses a row on the first lookup, as if another writer inserted it a moment ago."""

    def __init__(self, session: Session) -> None:
        super().__init__(session)
        self.lookups = 0

    def get_by_path(self, path: str) -> FileRecord | None:
        self.lookups += 1
        return None if self.lookups == 1 else super().get_by_path(path)


def test_sync_file_survives_a_concurrent_insert(session: Session) -> None:
    sync(files_service(session), "/w/a.pdf", b"a")  # the "other writer"
    repository = LaggingRepository(session)

    assert sync(FilesService(repository), "/w/a.pdf", b"a") == SyncOutcome.UNCHANGED
    assert repository.lookups == 2
