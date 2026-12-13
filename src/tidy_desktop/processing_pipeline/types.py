"""Types shared by the pipeline: what a stage looks like and what it receives."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from tidy_desktop.processing_queue.types import Job


@dataclass
class StageContext:
    """Passed through every stage of one run. A stage reads earlier results and adds its own."""

    job: Job
    path: Path
    # Results keyed by stage name, e.g. {"extract_text": "..."}. Later stages read earlier ones.
    results: dict[str, Any] = field(default_factory=dict)


class Stage(Protocol):
    """One step of processing a file, like extracting text or picking a category.

    Raising any exception fails the whole run, and the queue decides whether to retry.
    """

    name: str

    def run(self, context: StageContext) -> None: ...
