from tidy_desktop.watcher.debounce import Debouncer


class FakeClock:
    """A clock that only moves when the test says so."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_path_is_ready_after_quiet_period() -> None:
    clock = FakeClock()
    debouncer = Debouncer(quiet_seconds=2, clock=clock)
    debouncer.push("/a")

    clock.now = 1.9
    assert debouncer.pop_ready() == []
    clock.now = 2.0
    assert debouncer.pop_ready() == ["/a"]


def test_burst_of_events_comes_out_once() -> None:
    clock = FakeClock()
    debouncer = Debouncer(quiet_seconds=2, clock=clock)
    for t in [0.0, 0.5, 1.0, 1.5]:  # created, then modified three times
        clock.now = t
        debouncer.push("/a")

    clock.now = 3.0
    assert debouncer.pop_ready() == []  # the last event at 1.5 pushed the deadline to 3.5
    clock.now = 3.5
    assert debouncer.pop_ready() == ["/a"]
    assert debouncer.pop_ready() == []  # handed out only once
    assert len(debouncer) == 0


def test_paths_are_tracked_separately() -> None:
    clock = FakeClock()
    debouncer = Debouncer(quiet_seconds=1, clock=clock)
    debouncer.push("/a")
    clock.now = 0.5
    debouncer.push("/b")

    clock.now = 1.0
    assert debouncer.pop_ready() == ["/a"]
    clock.now = 1.5
    assert debouncer.pop_ready() == ["/b"]


def test_discard_forgets_a_path() -> None:
    clock = FakeClock()
    debouncer = Debouncer(quiet_seconds=1, clock=clock)
    debouncer.push("/a")
    debouncer.discard("/a")
    debouncer.discard("/never-pushed")

    clock.now = 5
    assert debouncer.pop_ready() == []
