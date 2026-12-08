import hashlib
from datetime import UTC

import pytest
from sqlalchemy.orm import Session

from tidy_desktop.files.schemas import FileCreate
from tidy_desktop.files.service import FileAlreadyExistsError, FilesService


def make_file(path: str = "/Users/me/Desktop/notes.txt", content: bytes = b"hello") -> FileCreate:
    return FileCreate(path=path, hash=hashlib.sha256(content).hexdigest(), size=len(content))


def test_add_stores_file_and_returns_it(session: Session) -> None:
    data = make_file()

    result = FilesService(session).add(data)

    assert result.id is not None
    assert (result.path, result.hash, result.size) == (data.path, data.hash, data.size)
    assert result.created_at.tzinfo == UTC


def test_add_rejects_duplicate_path(session: Session) -> None:
    service = FilesService(session)
    service.add(make_file())

    with pytest.raises(FileAlreadyExistsError):
        service.add(make_file(content=b"different content, same path"))


def test_list_all_returns_files_in_insert_order(session: Session) -> None:
    service = FilesService(session)
    first = service.add(make_file("/a.txt"))
    second = service.add(make_file("/b.txt"))

    assert service.list_all() == [first, second]


def test_list_all_is_empty_with_no_files(session: Session) -> None:
    assert FilesService(session).list_all() == []


def test_get_returns_file(session: Session) -> None:
    service = FilesService(session)
    added = service.add(make_file())

    assert service.get(added.id) == added


def test_get_returns_none_for_unknown_id(session: Session) -> None:
    assert FilesService(session).get(999) is None
