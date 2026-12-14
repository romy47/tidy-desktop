from pathlib import Path

import pytest

from tidy_desktop.processing_pipeline.core.runner import PipelineRunner
from tidy_desktop.processing_pipeline.core.types import StageContext
from tidy_desktop.processing_queue.types import Job


def make_job(path: str = "/w/a.pdf") -> Job:
    return Job(file_id=1, path=path, folder="/w", file_type="pdf", attempts=1)


class RecordingStage:
    """Appends its name and the context it was given to a shared list."""

    def __init__(self, name: str, calls: list[tuple[str, StageContext]]) -> None:
        self.name = name
        self._calls = calls

    def run(self, context: StageContext) -> None:
        self._calls.append((self.name, context))


class FailingStage:
    name = "failing"

    def run(self, context: StageContext) -> None:
        raise ValueError("cannot read file")


def test_runs_stages_in_order_with_a_shared_context() -> None:
    calls: list[tuple[str, StageContext]] = []
    runner = PipelineRunner([RecordingStage("first", calls), RecordingStage("second", calls)])

    context = runner.run(make_job())

    assert calls == [("first", context), ("second", context)]
    assert context.path == Path("/w/a.pdf")


def test_a_stage_error_stops_the_run_and_propagates() -> None:
    calls: list[tuple[str, StageContext]] = []
    runner = PipelineRunner([FailingStage(), RecordingStage("after", calls)])

    with pytest.raises(ValueError, match="cannot read file"):
        runner.run(make_job())
    assert calls == []
