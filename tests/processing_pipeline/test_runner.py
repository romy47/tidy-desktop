from pathlib import Path

import pytest

from tidy_desktop.processing_pipeline.runner import PipelineRunner
from tidy_desktop.processing_pipeline.stages.dummy_stage import DummyStage
from tidy_desktop.processing_pipeline.types import StageContext
from tidy_desktop.processing_queue.types import Job


def make_job(path: str = "/w/a.pdf") -> Job:
    return Job(file_id=1, path=path, folder="/w", file_type="pdf", attempts=1)


class RecordingStage:
    """Appends its name to a shared list, and sees what earlier stages saved."""

    def __init__(self, name: str, calls: list[str]) -> None:
        self.name = name
        self._calls = calls

    def run(self, context: StageContext) -> None:
        self._calls.append(self.name)
        context.results[self.name] = sorted(context.results)


class FailingStage:
    name = "failing"

    def run(self, context: StageContext) -> None:
        raise ValueError("cannot read file")


def test_runs_stages_in_order_with_a_shared_context() -> None:
    calls: list[str] = []
    runner = PipelineRunner([RecordingStage("first", calls), RecordingStage("second", calls)])

    context = runner.run(make_job())

    assert calls == ["first", "second"]
    assert context.path == Path("/w/a.pdf")
    assert context.results == {"first": [], "second": ["first"]}


def test_a_stage_error_stops_the_run_and_propagates() -> None:
    calls: list[str] = []
    runner = PipelineRunner([FailingStage(), RecordingStage("after", calls)])

    with pytest.raises(ValueError, match="cannot read file"):
        runner.run(make_job())
    assert calls == []


def test_dummy_stage_records_the_file_size(tmp_path: Path) -> None:
    file = tmp_path / "a.pdf"
    file.write_bytes(b"12345")

    context = PipelineRunner([DummyStage()]).run(make_job(str(file)))

    assert context.results == {"dummy": 5}
