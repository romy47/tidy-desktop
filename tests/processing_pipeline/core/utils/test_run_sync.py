import asyncio
import threading

from tidy_desktop.processing_pipeline.core.utils.run_sync import run_sync


async def current_loop() -> asyncio.AbstractEventLoop:
    return asyncio.get_running_loop()


def test_returns_the_coroutine_result() -> None:
    async def answer() -> int:
        return 42

    assert run_sync(answer()) == 42


def test_reuses_one_loop_across_calls() -> None:
    first, second = run_sync(current_loop()), run_sync(current_loop())
    assert first is second
    assert not first.is_closed()


def test_each_thread_gets_its_own_loop() -> None:
    loops: list[asyncio.AbstractEventLoop] = []
    thread = threading.Thread(target=lambda: loops.append(run_sync(current_loop())))
    thread.start()
    thread.join()
    assert loops[0] is not run_sync(current_loop())
