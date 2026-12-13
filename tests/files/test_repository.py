import pytest
from sqlalchemy.orm import Session

from tidy_desktop.files.errors import FileAlreadyExistsError
from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.repository import FilesRepository


def record(path: str = "/w/a.pdf", hash: str = "a" * 64) -> FileRecord:
    return FileRecord(path=path, folder="/w", hash=hash, size=1, file_type="pdf")


def test_insert_then_get_and_get_by_path(session: Session) -> None:
    repository = FilesRepository(session)
    inserted = repository.insert(record())

    assert repository.get(inserted.id) is inserted
    assert repository.get_by_path("/w/a.pdf") is inserted
    assert repository.get_by_path("/w/missing.pdf") is None


def test_insert_with_taken_path_raises(session: Session) -> None:
    repository = FilesRepository(session)
    repository.insert(record())

    with pytest.raises(FileAlreadyExistsError):
        repository.insert(record(hash="b" * 64))
    assert len(repository.list_all()) == 1  # rolled back, the session is still usable


def test_save_writes_changes(session: Session) -> None:
    repository = FilesRepository(session)
    row = repository.insert(record())
    row.status = "duplicate"
    repository.save(row)
    session.expire_all()  # forget cached objects, so the next read comes from the database

    found = repository.get_by_path("/w/a.pdf")
    assert found is not None
    assert found.status == "duplicate"


def test_save_with_taken_path_raises_and_restores_the_row(session: Session) -> None:
    repository = FilesRepository(session)
    row = repository.insert(record("/w/a.pdf"))
    repository.insert(record("/w/b.pdf", hash="b" * 64))
    row.path = "/w/b.pdf"

    with pytest.raises(FileAlreadyExistsError):
        repository.save(row)
    assert row.path == "/w/a.pdf"


def test_hash_exists_elsewhere_ignores_the_same_path(session: Session) -> None:
    repository = FilesRepository(session)
    repository.insert(record("/w/a.pdf", hash="a" * 64))

    assert not repository.hash_exists_elsewhere("a" * 64, except_path="/w/a.pdf")
    assert repository.hash_exists_elsewhere("a" * 64, except_path="/w/copy.pdf")
    assert not repository.hash_exists_elsewhere("c" * 64, except_path="/w/copy.pdf")


def test_list_all_is_in_insert_order(session: Session) -> None:
    repository = FilesRepository(session)
    first = repository.insert(record("/w/b.pdf"))
    second = repository.insert(record("/w/a.pdf"))

    assert repository.list_all() == [first, second]
