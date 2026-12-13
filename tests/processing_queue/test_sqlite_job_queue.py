"""SqliteJobQueue and the queue queries behind it."""

import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from tidy_desktop.db import Base, enable_sqlite_concurrency
from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.types import FileStatus
from tidy_desktop.processing_queue.sqlite_job_queue import SqliteJobQueue, backoff_delay
from tidy_desktop.processing_queue.types import Job

START = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


class FakeClock:
    """Returns a fixed time that tests move forward by hand."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def make_queue(engine: Engine, clock: FakeClock, max_attempts: int = 3) -> SqliteJobQueue:
    return SqliteJobQueue(
        sessionmaker(engine),
        max_attempts=max_attempts,
        visibility_timeout=timedelta(seconds=600),
        backoff_base=timedelta(seconds=30),
        clock=clock,
    )


def add_files(engine: Engine, count: int = 1) -> list[int]:
    with Session(engine) as session:
        rows = [
            FileRecord(path=f"/w/{i}.pdf", folder="/w", hash=f"{i:064d}", size=1, file_type="pdf")
            for i in range(count)
        ]
        session.add_all(rows)
        session.commit()
        return [row.id for row in rows]


def load(engine: Engine, file_id: int) -> FileRecord:
    with Session(engine, expire_on_commit=False) as session:
        row = session.get(FileRecord, file_id)
        assert row is not None
        return row


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def test_backoff_delay_doubles_each_attempt() -> None:
    base = timedelta(seconds=30)
    assert [backoff_delay(n, base).total_seconds() for n in (1, 2, 3, 4)] == [30, 60, 120, 240]


def test_claim_next_returns_none_when_queue_is_empty(engine: Engine, clock: FakeClock) -> None:
    assert make_queue(engine, clock).claim_next() is None


def test_claim_next_marks_processing_and_counts_the_attempt(
    engine: Engine, clock: FakeClock
) -> None:
    (file_id,) = add_files(engine)

    job = make_queue(engine, clock).claim_next()

    assert job == Job(file_id=file_id, path="/w/0.pdf", folder="/w", file_type="pdf", attempts=1)
    row = load(engine, file_id)
    assert row.status == FileStatus.PROCESSING
    assert row.claimed_at is not None


def test_claim_next_takes_oldest_first_and_skips_claimed(engine: Engine, clock: FakeClock) -> None:
    first, second = add_files(engine, 2)
    queue = make_queue(engine, clock)

    claimed = [queue.claim_next(), queue.claim_next(), queue.claim_next()]

    assert [job.file_id if job else None for job in claimed] == [first, second, None]


def test_claim_next_skips_rows_whose_next_attempt_at_is_in_the_future(
    engine: Engine, clock: FakeClock
) -> None:
    add_files(engine)
    queue = make_queue(engine, clock)
    job = queue.claim_next()
    assert job is not None
    queue.fail(job, "boom")  # retry in 30 seconds

    clock.advance(29)
    assert queue.claim_next() is None
    clock.advance(1)
    retried = queue.claim_next()
    assert retried is not None
    assert retried.attempts == 2


def test_claim_next_reclaims_processing_rows_past_the_visibility_timeout(
    engine: Engine, clock: FakeClock
) -> None:
    add_files(engine)
    queue = make_queue(engine, clock)
    assert queue.claim_next() is not None  # this worker "crashes" and never reports back

    clock.advance(599)
    assert queue.claim_next() is None
    clock.advance(2)
    reclaimed = queue.claim_next()
    assert reclaimed is not None
    assert reclaimed.attempts == 2


def test_stuck_file_with_no_attempts_left_is_marked_failed(
    engine: Engine, clock: FakeClock
) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock, max_attempts=2)
    for _ in range(2):  # two claims whose workers both crash
        assert queue.claim_next() is not None
        clock.advance(601)

    assert queue.claim_next() is None
    row = load(engine, file_id)
    assert row.status == FileStatus.FAILED
    assert row.last_error is not None


def test_complete_marks_processed(engine: Engine, clock: FakeClock) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock)
    job = queue.claim_next()
    assert job is not None

    queue.complete(job)

    row = load(engine, file_id)
    assert row.status == FileStatus.PROCESSED
    assert row.claimed_at is None
    assert queue.claim_next() is None


def test_fail_schedules_a_retry_with_backoff(engine: Engine, clock: FakeClock) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock)
    job = queue.claim_next()
    assert job is not None

    queue.fail(job, "boom")

    row = load(engine, file_id)
    assert row.status == FileStatus.NEW
    assert row.last_error == "boom"
    assert row.claimed_at is None
    # SQLite keeps no time zone, so the value comes back naive (but it was stored as UTC).
    assert row.next_attempt_at == (START + timedelta(seconds=30)).replace(tzinfo=None)


def test_fail_on_the_last_attempt_marks_failed(engine: Engine, clock: FakeClock) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock, max_attempts=2)
    for wait in (30, 60):
        clock.advance(wait)
        job = queue.claim_next()
        assert job is not None
        queue.fail(job, f"boom {job.attempts}")

    clock.advance(10_000)
    assert queue.claim_next() is None
    row = load(engine, file_id)
    assert row.status == FileStatus.FAILED
    assert row.last_error == "boom 2"


def test_enqueue_resets_a_failed_file_to_new(engine: Engine, clock: FakeClock) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock, max_attempts=1)
    job = queue.claim_next()
    assert job is not None
    queue.fail(job, "boom")

    queue.enqueue(file_id)

    row = load(engine, file_id)
    assert (row.status, row.attempts, row.last_error) == (FileStatus.NEW, 0, None)
    again = queue.claim_next()
    assert again is not None
    assert again.attempts == 1


def test_two_workers_never_claim_the_same_file(tmp_path: Path, clock: FakeClock) -> None:
    """Real threads on a real database file, each with its own connections, like workers."""
    engine = create_engine(f"sqlite:///{tmp_path / 'queue.db'}")
    enable_sqlite_concurrency(engine)
    Base.metadata.create_all(engine)
    add_files(engine, 50)
    claimed: list[int] = []
    lock = threading.Lock()

    def worker() -> None:
        queue = make_queue(engine, clock)
        while (job := queue.claim_next()) is not None:
            with lock:
                claimed.append(job.file_id)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    engine.dispose()

    assert len(claimed) == 50
    assert len(set(claimed)) == 50


def take_over(queue: SqliteJobQueue, clock: FakeClock) -> tuple[Job, Job]:
    """Worker A claims the only file and stalls; worker B reclaims it after the timeout."""
    stalled = queue.claim_next()
    clock.advance(601)
    current = queue.claim_next()
    assert stalled is not None
    assert current is not None
    return stalled, current


def test_complete_after_a_takeover_changes_nothing(engine: Engine, clock: FakeClock) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock)
    stalled, current = take_over(queue, clock)

    queue.complete(stalled)

    row = load(engine, file_id)
    assert (row.status, row.attempts) == (FileStatus.PROCESSING, 2)
    queue.complete(current)
    assert load(engine, file_id).status == FileStatus.PROCESSED


def test_fail_after_a_takeover_changes_nothing(engine: Engine, clock: FakeClock) -> None:
    (file_id,) = add_files(engine)
    queue = make_queue(engine, clock)
    stalled, _ = take_over(queue, clock)

    queue.fail(stalled, "boom")

    row = load(engine, file_id)
    assert (row.status, row.last_error) == (FileStatus.PROCESSING, None)


def test_extend_claim_keeps_a_slow_job_from_being_reclaimed(
    engine: Engine, clock: FakeClock
) -> None:
    add_files(engine)
    queue = make_queue(engine, clock)
    job = queue.claim_next()
    assert job is not None

    clock.advance(500)
    assert queue.extend_claim(job) is True
    clock.advance(500)  # 1000 seconds since the claim, but only 500 since the heartbeat

    assert queue.claim_next() is None


def test_extend_claim_after_a_takeover_returns_false(engine: Engine, clock: FakeClock) -> None:
    add_files(engine)
    queue = make_queue(engine, clock)
    stalled, current = take_over(queue, clock)

    assert queue.extend_claim(stalled) is False
    assert queue.extend_claim(current) is True
