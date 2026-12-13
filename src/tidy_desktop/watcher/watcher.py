"""Watches folders and drops each new or changed file onto the belt (the files table).

This module only records files. Reading what's inside them is the processing pipeline's job.
"""

import logging
import os
import queue
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

from sqlalchemy.orm import Session
from watchdog.events import FileSystemEvent, FileSystemEventHandler, FileSystemMovedEvent
from watchdog.observers import Observer

from tidy_desktop.files.repository import FilesRepository
from tidy_desktop.files.service import FilesService
from tidy_desktop.files.types import SyncOutcome
from tidy_desktop.utils.hash_file import hash_file
from tidy_desktop.watcher.debounce import Debouncer
from tidy_desktop.watcher.filters import should_ignore

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]


class Ingestor:
    """Hashes one file and saves it through FilesService. Knows nothing about watchdog."""

    def __init__(self, session_factory: SessionFactory, folders: Sequence[Path]) -> None:
        self._session_factory = session_factory
        self._folders = list(folders)

    def folder_of(self, path: Path) -> Path | None:
        """The watched folder path lives in, or None if it's outside all of them or hidden.

        "Hidden" checks every part below the watched folder, so ~/Downloads/.git/x is skipped too.
        """
        for folder in self._folders:
            if path.is_relative_to(folder):
                parts = path.relative_to(folder).parts
                if parts and not any(should_ignore(part) for part in parts):
                    return folder
        return None

    def ingest(self, path: Path) -> SyncOutcome | None:
        """Record the file at path. None when it was skipped or is gone."""
        folder = self.folder_of(path)
        if folder is None or not path.is_file():
            return None
        try:
            # Hash before opening a session, so the slow part holds no database lock.
            digest = hash_file(path)
            size = path.stat().st_size
        except OSError as error:  # deleted mid-read, or no permission
            logger.warning("skipped %s: %s", path, error)
            return None
        with self._session_factory() as session:
            outcome = FilesService(FilesRepository(session)).sync_file(
                path=str(path), folder=str(folder), hash=digest, size=size
            )
        logger.info("%s %s", outcome, path)
        return outcome

    def ingest_move(self, src: Path, dest: Path) -> bool:
        """Follow a rename of a file we already know. False means dest should be ingested."""
        folder = self.folder_of(dest)
        if folder is None:
            return False
        with self._session_factory() as session:
            return FilesService(FilesRepository(session)).sync_moved_file(
                src_path=str(src), dest_path=str(dest), folder=str(folder)
            )

    def scan_existing(self) -> int:
        """Check files that were already there before the watcher started. Returns how many."""
        count = 0
        for folder in self._folders:
            for path in sorted(folder.rglob("*")):
                if self.ingest(path) is not None:
                    count += 1
        return count


class WatchHandler(FileSystemEventHandler):
    """Turns watchdog events into work for the watcher loop.

    watchdog calls these methods from its own thread, so they only take notes (the debouncer and
    a queue of renames). The slow work, hashing and the database, happens in the loop.
    """

    def __init__(self, debouncer: Debouncer, moves: "queue.SimpleQueue[tuple[Path, Path]]") -> None:
        self._debouncer = debouncer
        self._moves = moves

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._debouncer.push(_path(event.src_path))

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._debouncer.push(_path(event.src_path))

    def on_moved(self, event: FileSystemEvent) -> None:
        if event.is_directory or not isinstance(event, FileSystemMovedEvent):
            return
        src, dest = _path(event.src_path), _path(event.dest_path)
        self._debouncer.discard(src)
        self._moves.put((Path(src), Path(dest)))

    def on_deleted(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._debouncer.discard(_path(event.src_path))


class FolderWatcher:
    """Runs everything: an initial scan, the watchdog observer, and the loop that ingests files."""

    def __init__(
        self,
        ingestor: Ingestor,
        folders: Sequence[Path],
        debouncer: Debouncer,
        poll_seconds: float = 0.5,
    ) -> None:
        self.ingestor = ingestor
        self.folders = list(folders)
        self.debouncer = debouncer
        self.moves: queue.SimpleQueue[tuple[Path, Path]] = queue.SimpleQueue()
        self.handler = WatchHandler(debouncer, self.moves)
        self._poll_seconds = poll_seconds

    def process_pending(self) -> None:
        """One turn of the loop: follow renames, then ingest every path that has gone quiet."""
        while not self.moves.empty():
            src, dest = self.moves.get()
            if not self.ingestor.ingest_move(src, dest):
                # Unknown source, e.g. report.pdf.crdownload -> report.pdf. Browsers rename only
                # once the download is complete, so there's nothing to wait for.
                self.debouncer.discard(str(dest))
                self.ingestor.ingest(dest)
        for path in self.debouncer.pop_ready():
            self.ingestor.ingest(Path(path))

    def run(self, stop: threading.Event) -> None:
        """Watch until stop is set (Ctrl+C in __main__)."""
        observer = Observer()
        for folder in self.folders:
            folder.mkdir(parents=True, exist_ok=True)
            observer.schedule(self.handler, str(folder), recursive=True)
        observer.start()  # start before scanning, so files arriving mid-scan aren't missed
        try:
            logger.info("checked %d existing files", self.ingestor.scan_existing())
            logger.info("watching %s", ", ".join(map(str, self.folders)))
            while not stop.wait(self._poll_seconds):
                self.process_pending()
        finally:
            observer.stop()
            observer.join()


def _path(raw: bytes | str) -> str:
    """watchdog paths can be bytes or str; we always want str."""
    return os.fsdecode(raw)
