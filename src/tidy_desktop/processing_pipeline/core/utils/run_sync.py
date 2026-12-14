"""Runs a coroutine from synchronous code, on one event loop per thread.

asyncio.run makes a new loop each call and closes it after, which breaks an async client that
is reused across calls: its open connections belong to the closed loop ("Event loop is
closed"). Keeping one loop per thread lets every call share the client's connections.
"""

import asyncio
import threading
from collections.abc import Coroutine
from typing import Any

_local = threading.local()


def run_sync[T](coroutine: Coroutine[Any, Any, T]) -> T:
    """The coroutine's result, run on this thread's long-lived event loop."""
    # TODO: remove with the async pipeline, where stages await instead.
    runner: asyncio.Runner | None = getattr(_local, "runner", None)
    if runner is None:
        runner = asyncio.Runner()
        _local.runner = runner
    return runner.run(coroutine)
