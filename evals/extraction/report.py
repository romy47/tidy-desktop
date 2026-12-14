"""Saves a run as JSON and writes it up as a markdown report."""

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from statistics import mean

from evals.extraction.metrics import percentile
from evals.extraction.types import EngineName, RunResults, SampleResult, Task

# Columns in this order when a task has them; lower is better for cer and wer only.
SCORE_ORDER = [
    "cer",
    "wer",
    "word_f1",
    "taken_at",
    "camera_make",
    "camera_model",
    "location",
    "embedding_similarity",
    "keyword_recall",
    "rouge_l",
]


def save_run(run: RunResults, folder: Path) -> tuple[Path, Path]:
    """Write <started_at>-<label>.json and .md into folder, and return both paths."""
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{run.info.started_at:%Y-%m-%d-%H%M}-{run.info.label}"
    json_path, markdown_path = folder / f"{stem}.json", folder / f"{stem}.md"
    json_path.write_text(run.model_dump_json(indent=2))
    markdown_path.write_text(render_report(run))
    return json_path, markdown_path


def load_run(path: Path) -> RunResults:
    """A run saved by save_run, to compare against or report on again."""
    return RunResults.model_validate_json(path.read_text())


def render_report(run: RunResults) -> str:
    """Markdown with the run's settings, then one table per task with a row per engine:
    samples, errors, mean scores, p50 and p95 latency, tokens and cost per 100 files.

    Then a "Text layer vs scan" table that pairs each text PDF with its scanned twin, so pypdf
    and every OCR engine can be compared on the same page.

    Then a "Caption retrieval" table with recall@1, recall@5 and MRR per caption engine.
    """
    info = run.info
    files_per_minute = info.sample_count / info.wall_seconds * 60 if info.wall_seconds else 0.0
    lines = [
        f"# Extraction benchmark: {info.label}",
        "",
        f"Run on {info.started_at:%Y-%m-%d %H:%M} over {info.sample_count} files in "
        f"{info.wall_seconds:.1f} s ({files_per_minute:.1f} files per minute). "
        f"Engines: {', '.join(info.engines)}.",
        "",
        "Scores are means over the files without errors. Lower is better for cer and wer, "
        "higher for the rest. Latency is per file, cost per 100 files.",
    ]
    for task in info.tasks:
        task_results = [r for r in run.results if r.task == task]
        if task_results:
            lines += ["", f"## {task}", "", *_task_table(task_results)]
    lines += _scan_table(run.results)
    if run.retrieval:
        lines += [
            "",
            "## Caption retrieval",
            "",
            "Each engine's captions searched with reference captions and category names.",
            "",
            "| Engine | Queries | Recall@1 | Recall@5 | MRR |",
            "| --- | --- | --- | --- | --- |",
        ]
        for engine, scores in run.retrieval.items():
            lines.append(
                f"| {engine} | {scores.queries} | {scores.recall_at_1:.3f} | "
                f"{scores.recall_at_5:.3f} | {scores.mrr:.3f} |"
            )
    return "\n".join(lines) + "\n"


def _task_table(results: Sequence[SampleResult]) -> list[str]:
    """One row per engine, with a column per score the task has."""
    names = {name for r in results for name in r.scores}
    columns = [n for n in SCORE_ORDER if n in names] + sorted(names - set(SCORE_ORDER))
    header = ["Engine", "Files", "Errors", *columns, "p50 ms", "p95 ms", "Tokens", "Cost/100"]
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]

    by_engine: dict[EngineName, list[SampleResult]] = defaultdict(list)
    for result in results:
        by_engine[result.engine].append(result)
    for engine, engine_results in by_engine.items():
        ok = [r for r in engine_results if r.error is None]
        scores = [_mean_score(ok, name) for name in columns]
        latencies = [r.latency_ms for r in ok]
        p50 = f"{percentile(latencies, 50):.0f}" if latencies else "-"
        p95 = f"{percentile(latencies, 95):.0f}" if latencies else "-"
        tokens = (
            f"{mean(r.usage.input_tokens + r.usage.output_tokens for r in ok):.0f}" if ok else "-"
        )
        row = [engine, len(engine_results), len(engine_results) - len(ok), *scores]
        lines.append("| " + " | ".join(map(str, [*row, p50, p95, tokens, _cost(ok)])) + " |")
    return lines


def _scan_table(results: Sequence[SampleResult]) -> list[str]:
    """The text layer of each original PDF against every OCR engine on its scan, by CER."""
    scans = [r for r in results if r.scan_of and r.task == Task.OCR and r.error is None]
    if not scans:
        return []
    engines = list(dict.fromkeys(r.engine for r in scans))
    text_layer = {
        r.sample_id: r.scores.get("cer")
        for r in results
        if r.task == Task.PDF_TEXT and r.error is None
    }
    by_original: dict[str, dict[EngineName, float | None]] = defaultdict(dict)
    for r in scans:
        assert r.scan_of is not None
        by_original[r.scan_of][r.engine] = r.scores.get("cer")

    header = ["Original PDF", "pypdf on the original", *(f"{e} on the scan" for e in engines)]
    lines = [
        "",
        "## Text layer vs scan",
        "",
        "CER on the same page: read from the PDF's text layer, and OCR'd from its scan.",
        "",
        "| " + " | ".join(header) + " |",
        "|" + " --- |" * len(header),
    ]
    for original, by_engine in sorted(by_original.items()):
        cells = [_number(text_layer.get(original)), *(_number(by_engine.get(e)) for e in engines)]
        lines.append(f"| {original} | " + " | ".join(cells) + " |")
    return lines


def _mean_score(results: Sequence[SampleResult], name: str) -> str:
    values = [r.scores[name] for r in results if name in r.scores]
    return _number(mean(values) if values else None)


def _cost(results: Sequence[SampleResult]) -> str:
    """Mean cost per file times 100, or "unknown" if a call had no price."""
    if not results:
        return "-"
    costs = [r.usage.cost_usd for r in results]
    if any(cost is None for cost in costs):
        return "unknown"
    return f"${mean(c for c in costs if c is not None) * 100:.2f}"


def _number(value: float | None) -> str:
    return "-" if value is None else f"{value:.3f}"
