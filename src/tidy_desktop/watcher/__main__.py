"""Run the watcher: make watch, or uv run python -m tidy_desktop.watcher"""

import contextlib
import logging
import signal
import threading

from tidy_desktop.config import get_settings
from tidy_desktop.db import SessionLocal
from tidy_desktop.watcher.debounce import Debouncer
from tidy_desktop.watcher.watcher import FolderWatcher, Ingestor


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    folders = settings.watch_folders
    watcher = FolderWatcher(
        Ingestor(SessionLocal, folders), folders, Debouncer(settings.watch_debounce_seconds)
    )
    stop = threading.Event()
    # Ctrl+C raises KeyboardInterrupt; `kill` (SIGTERM) sets the event so the loop exits cleanly.
    signal.signal(signal.SIGTERM, lambda _signum, _frame: stop.set())
    with contextlib.suppress(KeyboardInterrupt):
        watcher.run(stop)
    logging.info("stopped")


if __name__ == "__main__":
    main()
