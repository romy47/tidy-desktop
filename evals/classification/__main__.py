"""make eval-classification: uv run python -m evals.classification [--classifier always_other]

Free and deterministic until a classifier calls a model, so it can run in CI.
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from evals.classification.classifiers import CLASSIFIERS
from evals.classification.evaluate import evaluate
from evals.classification.report import render_report, save_run
from evals.classification.samples import load_samples

RESULTS_DIR = Path("evals/classification/results")


def build_parser() -> argparse.ArgumentParser:
    """--classifier, --label, --fake-downloads and --out, with defaults that cost nothing."""
    parser = argparse.ArgumentParser(description="Score a file type classifier.")
    parser.add_argument("--classifier", choices=sorted(CLASSIFIERS), default="always_other")
    parser.add_argument("--label", default="local", help="names the run, e.g. baseline")
    parser.add_argument("--fake-downloads", type=Path, default=Path("fake_downloads"))
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    return parser


def main() -> None:
    """Load samples, classify each one, score them, save the results and print the report.

    Exits with a hint to run make fake-files when the manifest is missing.
    """
    args = build_parser().parse_args()
    manifest = args.fake_downloads.with_name(f"{args.fake_downloads.name}.manifest.json")
    if not manifest.exists():
        sys.exit(f"{manifest} not found: run make fake-files first")
    samples = load_samples(args.fake_downloads, manifest)
    if not samples:
        sys.exit(f"no files with a doc_type in {manifest}: run make fake-files again")

    run = evaluate(CLASSIFIERS[args.classifier], samples, args.label, datetime.now())
    json_path, markdown_path = save_run(run, args.out)
    print(render_report(run))
    print(f"saved {markdown_path} and {json_path}")


if __name__ == "__main__":
    main()
