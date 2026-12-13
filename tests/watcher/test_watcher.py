import hashlib
from pathlib import Path

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from watchdog.events import (
    DirCreatedEvent,
    FileCreatedEvent,
    FileDeletedEvent,
    FileModifiedEvent,
    FileMovedEvent,
)

from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.types import SyncOutcome
from tidy_desktop.watcher.debounce import Debouncer
from tidy_desktop.watcher.watcher import FolderWatcher, Ingestor


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def downloads(tmp_path: Path) -> Path:
    folder = (tmp_path / "Downloads").resolve()  # macOS tmp dirs live behind a symlink
    folder.mkdir()
    return folder


@pytest.fixture
def desktop(tmp_path: Path) -> Path:
    folder = (tmp_path / "Desktop").resolve()
    folder.mkdir()
    return folder


@pytest.fixture
def ingestor(engine: Engine, downloads: Path, desktop: Path) -> Ingestor:
    return Ingestor(lambda: Session(engine), [downloads, desktop])


def rows(engine: Engine) -> list[FileRecord]:
    with Session(engine) as session:
        return list(session.scalars(select(FileRecord).order_by(FileRecord.id)))


# Ingestor


def test_ingest_records_a_new_file(ingestor: Ingestor, engine: Engine, downloads: Path) -> None:
    file = downloads / "Invoice.PDF"
    file.write_bytes(b"invoice")

    assert ingestor.ingest(file) == SyncOutcome.CREATED

    [row] = rows(engine)
    assert row.path == str(file)
    assert row.folder == str(downloads)
    assert row.hash == hashlib.sha256(b"invoice").hexdigest()
    assert row.size == len(b"invoice")
    assert row.file_type == "pdf"
    assert (row.status, row.attempts, row.last_error) == ("new", 0, None)


def test_ingest_stores_the_watched_folder_for_nested_files(
    ingestor: Ingestor, engine: Engine, desktop: Path
) -> None:
    nested = desktop / "taxes" / "2026"
    nested.mkdir(parents=True)
    (nested / "w2.pdf").write_bytes(b"w2")

    ingestor.ingest(nested / "w2.pdf")

    assert rows(engine)[0].folder == str(desktop)


def test_same_content_in_another_folder_is_a_duplicate(
    ingestor: Ingestor, engine: Engine, downloads: Path, desktop: Path
) -> None:
    (downloads / "ticket.pdf").write_bytes(b"ticket")
    (desktop / "ticket (1).pdf").write_bytes(b"ticket")

    assert ingestor.ingest(downloads / "ticket.pdf") == SyncOutcome.CREATED
    assert ingestor.ingest(desktop / "ticket (1).pdf") == SyncOutcome.DUPLICATE
    assert [row.status for row in rows(engine)] == ["new", "duplicate"]


@pytest.mark.parametrize(
    "relative", ["movie.mp4.crdownload", ".DS_Store", ".git/config", "~$notes.docx"]
)
def test_ingest_skips_ignored_paths(
    ingestor: Ingestor, engine: Engine, downloads: Path, relative: str
) -> None:
    file = downloads / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(b"x")

    assert ingestor.ingest(file) is None
    assert rows(engine) == []


def test_ingest_skips_files_outside_watched_folders(
    ingestor: Ingestor, engine: Engine, tmp_path: Path
) -> None:
    file = tmp_path / "elsewhere.txt"
    file.write_bytes(b"x")

    assert ingestor.ingest(file) is None


def test_ingest_skips_folders_and_vanished_files(ingestor: Ingestor, downloads: Path) -> None:
    (downloads / "subfolder").mkdir()

    assert ingestor.ingest(downloads / "subfolder") is None
    assert ingestor.ingest(downloads / "gone.pdf") is None


def test_scan_existing_records_what_is_already_there(
    ingestor: Ingestor, engine: Engine, downloads: Path, desktop: Path
) -> None:
    (downloads / "a.pdf").write_bytes(b"a")
    (downloads / "b.pdf.part").write_bytes(b"b")
    (desktop / "c.png").write_bytes(b"c")

    assert ingestor.scan_existing() == 2
    assert sorted(Path(row.path).name for row in rows(engine)) == ["a.pdf", "c.png"]


# FolderWatcher with hand-made watchdog events (no real observer thread)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def watcher(ingestor: Ingestor, downloads: Path, desktop: Path, clock: FakeClock) -> FolderWatcher:
    return FolderWatcher(ingestor, [downloads, desktop], Debouncer(quiet_seconds=2, clock=clock))


def test_burst_of_events_is_recorded_once_after_it_settles(
    watcher: FolderWatcher, engine: Engine, downloads: Path, clock: FakeClock
) -> None:
    file = downloads / "photo.jpg"
    file.write_bytes(b"photo")
    watcher.handler.on_created(FileCreatedEvent(str(file)))
    watcher.handler.on_modified(FileModifiedEvent(str(file)))

    watcher.process_pending()
    assert rows(engine) == []  # still settling

    clock.now = 2
    watcher.process_pending()
    assert len(rows(engine)) == 1


def test_finished_download_rename_is_recorded(
    watcher: FolderWatcher, engine: Engine, downloads: Path, clock: FakeClock
) -> None:
    partial = downloads / "report.pdf.crdownload"
    partial.write_bytes(b"report")
    watcher.handler.on_created(FileCreatedEvent(str(partial)))
    final = downloads / "report.pdf"
    partial.rename(final)
    watcher.handler.on_moved(FileMovedEvent(str(partial), str(final)))

    clock.now = 2
    watcher.process_pending()

    assert [row.path for row in rows(engine)] == [str(final)]


def test_renaming_a_known_file_updates_its_row(
    watcher: FolderWatcher, engine: Engine, downloads: Path, desktop: Path
) -> None:
    old = downloads / "scan.jpg"
    old.write_bytes(b"scan")
    watcher.ingestor.ingest(old)
    new = desktop / "passport.jpeg"
    old.rename(new)

    watcher.handler.on_moved(FileMovedEvent(str(old), str(new)))
    watcher.process_pending()

    [row] = rows(engine)
    assert (row.path, row.folder, row.file_type) == (str(new), str(desktop), "jpeg")


def test_deleted_file_is_dropped_from_the_debouncer(
    watcher: FolderWatcher, downloads: Path
) -> None:
    file = str(downloads / "temp.txt")
    watcher.handler.on_created(FileCreatedEvent(file))
    watcher.handler.on_deleted(FileDeletedEvent(file))

    assert len(watcher.debouncer) == 0


def test_directory_events_are_ignored(watcher: FolderWatcher, downloads: Path) -> None:
    watcher.handler.on_created(DirCreatedEvent(str(downloads / "new folder")))

    assert len(watcher.debouncer) == 0
