from datetime import datetime
from pathlib import Path

from evals.datasets.fake_downloads.types import DatasetName
from evals.extraction.report import load_run, render_report, save_run
from evals.extraction.types import (
    EngineName,
    RetrievalScores,
    RunInfo,
    RunResults,
    SampleResult,
    Task,
    Usage,
)


def result(
    sample_id: str,
    task: Task,
    engine: EngineName,
    cer: float | None,
    latency_ms: float,
    cost_usd: float = 0.0,
    error: str | None = None,
    scan_of: str | None = None,
) -> SampleResult:
    return SampleResult(
        sample_id=sample_id,
        dataset=DatasetName.FAKE_DOWNLOADS,
        task=task,
        engine=engine,
        output="",
        latency_ms=latency_ms,
        usage=Usage(calls=1 if cost_usd else 0, cost_usd=cost_usd),
        scores={} if cer is None else {"cer": cer},
        error=error,
        scan_of=scan_of,
    )


ORIGINAL, SCAN = "fake_downloads/a.pdf", "fake_downloads/a_scanned.pdf"
RUN = RunResults(
    info=RunInfo(
        label="sync-baseline",
        started_at=datetime(2026, 12, 14, 9, 30),
        wall_seconds=12.5,
        engines=(EngineName.PYPDF, EngineName.TESSERACT, EngineName.HAIKU),
        tasks=(Task.PDF_TEXT, Task.OCR),
        sample_count=3,
    ),
    results=(
        result(ORIGINAL, Task.PDF_TEXT, EngineName.PYPDF, 0.0, 5.0),
        result(SCAN, Task.OCR, EngineName.TESSERACT, 0.08, 900.0, scan_of=ORIGINAL),
        result(SCAN, Task.OCR, EngineName.HAIKU, 0.02, 2500.0, 0.003, scan_of=ORIGINAL),
        result("fake_downloads/b.png", Task.OCR, EngineName.TESSERACT, 0.12, 700.0),
        result("fake_downloads/b.png", Task.OCR, EngineName.HAIKU, None, 0.0, error="Timeout"),
    ),
    retrieval={
        EngineName.GEMMA4: RetrievalScores(queries=40, recall_at_1=0.55, recall_at_5=0.9, mrr=0.68)
    },
)


def test_report_names_the_run() -> None:
    report = render_report(RUN)
    assert "sync-baseline" in report
    assert "12.5" in report  # wall-clock seconds


def test_report_has_a_table_per_task_with_a_row_per_engine() -> None:
    report = render_report(RUN)
    assert "## pdf_text" in report
    assert "## ocr" in report
    ocr = report.split("## ocr")[1]
    assert "| tesseract |" in ocr
    assert "| haiku |" in ocr
    assert "| pypdf |" not in ocr


def test_report_shows_mean_scores_latency_and_cost() -> None:
    ocr = render_report(RUN).split("## ocr")[1]
    tesseract = next(line for line in ocr.splitlines() if line.startswith("| tesseract |"))
    assert "0.100" in tesseract  # mean cer of 0.08 and 0.12
    assert "800" in tesseract  # p50 latency in ms
    haiku = next(line for line in ocr.splitlines() if line.startswith("| haiku |"))
    assert "$0.30" in haiku  # $0.003 per file is $0.30 per 100 files
    assert "| 1 |" in haiku  # one error


def test_report_pairs_text_pdfs_with_their_scans() -> None:
    report = render_report(RUN)
    twins = report.split("## Text layer vs scan")[1]
    row = next(line for line in twins.splitlines() if "a.pdf" in line)
    assert "0.000" in row  # pypdf on the original
    assert "0.080" in row  # tesseract on the scan
    assert "0.020" in row  # haiku on the scan


def test_report_shows_caption_retrieval_per_engine() -> None:
    retrieval = render_report(RUN).split("## Caption retrieval")[1]
    row = next(line for line in retrieval.splitlines() if line.startswith("| gemma4 |"))
    assert "0.550" in row and "0.900" in row and "0.680" in row


def test_saved_runs_load_back_unchanged(tmp_path: Path) -> None:
    json_path, markdown_path = save_run(RUN, tmp_path)
    assert json_path.name == "2026-12-14-0930-sync-baseline.json"
    assert markdown_path.read_text() == render_report(RUN)
    assert load_run(json_path) == RUN
