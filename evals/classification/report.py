"""Saves a run as JSON and writes it up as a markdown report, like evals/extraction does."""

from pathlib import Path

from evals.classification.types import RunResults
from tidy_desktop.classification.types import DocumentType

MAX_MISTAKES = 20


def save_run(run: RunResults, folder: Path) -> tuple[Path, Path]:
    """Write <started_at>-<label>.json and .md into folder, and return both paths."""
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{run.started_at:%Y-%m-%d-%H%M}-{run.label}"
    json_path, markdown_path = folder / f"{stem}.json", folder / f"{stem}.md"
    json_path.write_text(run.model_dump_json(indent=2))
    markdown_path.write_text(render_report(run))
    return json_path, markdown_path


def load_run(path: Path) -> RunResults:
    """A run saved by save_run, to compare against or report on again."""
    return RunResults.model_validate_json(path.read_text())


def render_report(run: RunResults) -> str:
    """Markdown with:

    1. the run's settings: label, classifier, date, number of files
    2. accuracy and macro F1
    3. a table with a row per type: precision, recall, F1, support
    4. the confusion matrix, real types as rows and predicted types as columns
    5. up to 20 wrong answers (path, category, expected, predicted) to read by hand
    """
    lines = [
        f"# Classification eval: {run.label}",
        "",
        f"Run on {run.started_at:%Y-%m-%d %H:%M} with `{run.classifier}` over "
        f"{len(run.predictions)} files.",
        "",
        f"- **Accuracy:** {run.accuracy:.3f}",
        f"- **Macro F1:** {run.macro_f1:.3f} (every type counts the same, however rare)",
        "",
        "## Per type",
        "",
        "| Type | Precision | Recall | F1 | Support |",
        "| --- | --- | --- | --- | --- |",
    ]
    for label, s in run.per_class.items():
        lines.append(f"| {label} | {s.precision:.3f} | {s.recall:.3f} | {s.f1:.3f} | {s.support} |")
    lines += ["", *_confusion_table(run), *_mistakes(run)]
    return "\n".join(lines) + "\n"


def _confusion_table(run: RunResults) -> list[str]:
    """Rows are the real types, columns the predicted ones; the diagonal is right answers."""
    seen = set(run.confusion) | {p for row in run.confusion.values() for p in row}
    labels = [label for label in DocumentType if label in seen]
    lines = [
        "## Confusion matrix",
        "",
        "Rows are the real type, columns what the classifier answered.",
        "",
        "| Real \\ answered | " + " | ".join(labels) + " |",
        "| --- |" + " --- |" * len(labels),
    ]
    for expected in labels:
        row = run.confusion.get(expected, {})
        cells = [str(row.get(predicted, 0) or ".") for predicted in labels]
        lines.append(f"| {expected} | " + " | ".join(cells) + " |")
    return lines


def _mistakes(run: RunResults) -> list[str]:
    """The first wrong answers, to read before changing anything (error analysis)."""
    wrong = [p for p in run.predictions if not p.correct]
    if not wrong:
        return []
    lines = [
        "",
        f"## Wrong answers ({min(len(wrong), MAX_MISTAKES)} of {len(wrong)})",
        "",
        "| File | Category | Real | Answered |",
        "| --- | --- | --- | --- |",
    ]
    for p in wrong[:MAX_MISTAKES]:
        lines.append(
            f"| {p.sample.path.name} | {p.sample.category} | {p.sample.expected} | {p.predicted} |"
        )
    return lines
