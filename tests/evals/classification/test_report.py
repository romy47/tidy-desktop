"""Running the eval end to end, and the markdown report."""

from datetime import datetime
from pathlib import Path

from evals.classification.classifiers import AlwaysOther
from evals.classification.evaluate import evaluate
from evals.classification.report import load_run, render_report, save_run
from evals.classification.types import RunResults, Sample
from evals.datasets.fake_downloads.types import DatasetName
from tidy_desktop.classification.types import DocumentType

STARTED = datetime(2026, 12, 18, 9, 30)


def sample(name: str, expected: DocumentType) -> Sample:
    return Sample(
        path=Path(name), expected=expected, dataset=DatasetName.FAKE_DOWNLOADS, category="x"
    )


def baseline_run() -> RunResults:
    samples = [
        sample("Receipt-1.pdf", DocumentType.RECEIPT),
        sample("Receipt-2.pdf", DocumentType.RECEIPT),
        sample("photo.jpg", DocumentType.PHOTO),
        sample("archive.zip", DocumentType.OTHER),
    ]
    return evaluate(AlwaysOther(), samples, "baseline", STARTED)


def test_evaluate_scores_the_baseline() -> None:
    run = baseline_run()
    assert run.classifier == "always_other"
    assert run.accuracy == 0.25
    assert run.confusion[DocumentType.RECEIPT] == {DocumentType.OTHER: 2}
    assert run.per_class[DocumentType.RECEIPT].f1 == 0.0


def test_report_shows_scores_and_confusion_matrix() -> None:
    report = render_report(baseline_run())
    assert "# Classification eval: baseline" in report
    assert "**Accuracy:** 0.250" in report
    assert "| receipt | 0.000 | 0.000 | 0.000 | 2 |" in report
    assert "| Real \\ answered | receipt | photo | other |" in report
    assert "| receipt | . | . | 2 |" in report
    assert "## Wrong answers (3 of 3)" in report
    assert "| Receipt-1.pdf | x | receipt | other |" in report


def test_saved_run_loads_back(tmp_path: Path) -> None:
    run = baseline_run()
    json_path, markdown_path = save_run(run, tmp_path)
    assert json_path.name == "2026-12-18-0930-baseline.json"
    assert markdown_path.read_text() == render_report(run)
    assert load_run(json_path) == run
