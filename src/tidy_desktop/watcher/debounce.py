"""Waits until a file has had no new events for a while, so the watcher processes it once."""

import threading
import time
from collections.abc import Callable


class Debouncer:
    """Remembers the last time each path changed, and hands it out once it has been quiet.

    Saving or downloading one file can fire many events in a row (created, modified, modified...).
    Each new event pushes that path's deadline back, so we hash the file once, after it settles.

    watchdog calls push() from its own thread while the watcher loop calls pop_ready(), so a
    lock guards the dict. The clock is a parameter so tests can move time forward by hand.
    """

    def __init__(self, quiet_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._quiet_seconds = quiet_seconds
        self._clock = clock
        self._last_event: dict[str, float] = {}
        self._lock = threading.Lock()

    def push(self, path: str) -> None:
        with self._lock:
            self._last_event[path] = self._clock()

    def discard(self, path: str) -> None:
        with self._lock:
            self._last_event.pop(path, None)

    def pop_ready(self) -> list[str]:
        """Paths with no event for quiet_seconds, removed so each is returned only once."""
        now = self._clock()
        with self._lock:
            ready = [p for p, t in self._last_event.items() if now - t >= self._quiet_seconds]
            for path in ready:
                del self._last_event[path]
        return sorted(ready)

    def __len__(self) -> int:
        with self._lock:
            return len(self._last_event)
