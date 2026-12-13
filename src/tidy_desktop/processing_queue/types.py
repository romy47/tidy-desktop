"""Types of the processing queue: the job a worker gets, and what a queue must offer."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Job:
    """One claimed file, handed from the queue to a worker.

    A plain snapshot instead of a FileRecord, so the worker holds no database session while the
    (slow) pipeline runs.
    """

    file_id: int
    path: str
    folder: str
    file_type: str | None
    attempts: int  # including this one, so 1 on the first run


class JobQueue(Protocol):
    """What a worker needs from a queue. Implemented by SqliteJobQueue."""

    def enqueue(self, file_id: int) -> None:
        """Put a file (back) in line: status new, ready to be claimed right away."""
        ...

    def claim_next(self) -> Job | None:
        """Atomically take the next due file and mark it processing. None when nothing is due."""
        ...

    def extend_claim(self, job: Job) -> bool:
        """Keep the claim from expiring. False if another worker took the file over."""
        ...

    def complete(self, job: Job) -> None:
        """The pipeline succeeded: mark the file processed."""
        ...

    def fail(self, job: Job, error: str) -> None:
        """The pipeline raised: retry later with backoff, or mark failed if attempts ran out."""
        ...
