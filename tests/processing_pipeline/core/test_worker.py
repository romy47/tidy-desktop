import threading
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.types import FileStatus
from tidy_desktop.processing_pipeline.core.runner import PipelineRunner
from tidy_desktop.processing_pipeline.core.types import StageContext
from tidy_desktop.processing_pipeline.core.worker import Worker
from tidy_desktop.processing_queue.sqlite_job_queue import SqliteJobQueue
from tidy_desktop.processing_queue.types import Job


def make_job(file_id: int = 1) -> Job:
    return Job(file_id=file_id, path="/w/a.pdf", folder="/w", file_type="pdf", attempts=1)


class FakeQueue:
    """A JobQueue that hands out a fixed list of jobs and records what happened to them."""

    def __init__(self, jobs: list[Job]) -> None:
        self.jobs = list(jobs)
        self.completed: list[Job] = []
        self.failed: list[tuple[Job, str]] = []
        self.extended: list[Job] = []
        self.claim_is_ours = True

    def enqueue(self, file_id: int) -> None:
        raise AssertionError("the worker never enqueues")

    def claim_next(self) -> Job | None:
        return self.jobs.pop(0) if self.jobs else None

    def extend_claim(self, job: Job) -> bool:
        self.extended.append(job)
        return self.claim_is_ours

    def complete(self, job: Job) -> None:
        self.completed.append(job)

    def fail(self, job: Job, error: str) -> None:
        self.failed.append((job, error))


class PassingStage:
    name = "passing"

    def run(self, context: StageContext) -> None:
        pass


class ReadsFileStage:
    """Fails with FileNotFoundError when the job's file is gone, like a real stage would."""

    name = "reads_file"

    def run(self, context: StageContext) -> None:
        context.path.stat()


class SlowStage:
    name = "slow"

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds

    def run(self, context: StageContext) -> None:
        time.sleep(self._seconds)


class FailingStage:
    name = "failing"

    def run(self, context: StageContext) -> None:
        raise ValueError("cannot read file")


def test_process_next_job_returns_false_when_nothing_is_due() -> None:
    queue = FakeQueue([])
    worker = Worker(queue, PipelineRunner([PassingStage()]), poll_interval=0, heartbeat_interval=60)

    assert worker.process_next_job() is False


def test_process_next_job_completes_a_job_that_succeeds() -> None:
    job = make_job()
    queue = FakeQueue([job])
    worker = Worker(queue, PipelineRunner([PassingStage()]), poll_interval=0, heartbeat_interval=60)

    assert worker.process_next_job() is True
    assert queue.completed == [job]
    assert queue.failed == []


def test_process_next_job_fails_a_job_whose_stage_raises() -> None:
    job = make_job()
    queue = FakeQueue([job])
    worker = Worker(queue, PipelineRunner([FailingStage()]), poll_interval=0, heartbeat_interval=60)

    assert worker.process_next_job() is True
    assert queue.completed == []
    assert queue.failed == [(job, "ValueError: cannot read file")]


def test_run_processes_every_job_then_stops_when_the_event_is_set() -> None:
    queue = FakeQueue([make_job(1), make_job(2)])
    worker = Worker(
        queue, PipelineRunner([PassingStage()]), poll_interval=0.01, heartbeat_interval=60
    )
    stop = threading.Event()
    thread = threading.Thread(target=worker.run, args=(stop,))

    thread.start()
    while len(queue.completed) < 2 and thread.is_alive():
        stop.wait(0.01)
    stop.set()
    thread.join(timeout=1)

    assert not thread.is_alive()
    assert [job.file_id for job in queue.completed] == [1, 2]


def test_worker_processes_a_real_file_end_to_end(engine: Engine, tmp_path: Path) -> None:
    file = tmp_path / "a.pdf"
    file.write_bytes(b"12345")
    missing = tmp_path / "gone.pdf"
    with Session(engine) as session:
        session.add_all(
            [
                FileRecord(path=str(file), folder=str(tmp_path), hash="a" * 64, size=5),
                FileRecord(path=str(missing), folder=str(tmp_path), hash="b" * 64, size=5),
            ]
        )
        session.commit()
    queue = SqliteJobQueue(
        sessionmaker(engine),
        max_attempts=3,
        visibility_timeout=timedelta(minutes=10),
        backoff_base=timedelta(seconds=30),
    )
    worker = Worker(
        queue, PipelineRunner([ReadsFileStage()]), poll_interval=0, heartbeat_interval=60
    )

    while worker.process_next_job():
        pass

    with Session(engine) as session:
        rows = {row.path: row for row in session.query(FileRecord)}
    assert rows[str(file)].status == FileStatus.PROCESSED
    assert rows[str(missing)].status == FileStatus.NEW  # waiting for its retry
    assert (rows[str(missing)].last_error or "").startswith("FileNotFoundError")


def test_heartbeat_extends_the_claim_while_a_slow_job_runs() -> None:
    job = make_job()
    queue = FakeQueue([job])
    worker = Worker(
        queue, PipelineRunner([SlowStage(0.2)]), poll_interval=0, heartbeat_interval=0.02
    )

    worker.process_next_job()
    extended_during_job = len(queue.extended)
    time.sleep(0.1)

    assert extended_during_job >= 3
    assert len(queue.extended) == extended_during_job  # heartbeat stopped with the job
    assert queue.completed == [job]


def test_heartbeat_stops_when_the_claim_is_lost() -> None:
    queue = FakeQueue([make_job()])
    queue.claim_is_ours = False
    worker = Worker(
        queue, PipelineRunner([SlowStage(0.2)]), poll_interval=0, heartbeat_interval=0.02
    )

    worker.process_next_job()

    assert len(queue.extended) == 1
