"""Command line: uv run python -m evals.datasets.fake_downloads --out fake_downloads"""

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from evals.datasets.fake_downloads.generate import generate
from evals.datasets.public.download import CACHE_DIR


def main() -> None:
    """Generate the files, then write the manifest next to (not inside) the folder."""
    parser = argparse.ArgumentParser(description="Generate a fake Downloads folder.")
    parser.add_argument("--out", type=Path, default=Path("fake_downloads"))
    parser.add_argument("--count", type=int, default=150, help="top-level files and folders")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--duplicates", type=float, default=0.1, help="share of files to copy")
    parser.add_argument("--scans", type=int, default=20, help="text PDFs to add a scanned twin of")
    parser.add_argument(
        "--public", type=Path, default=CACHE_DIR, help="public samples to mix in (make eval-data)"
    )
    args = parser.parse_args()

    entries = generate(
        args.out, args.count, args.seed, datetime.now(), args.duplicates, args.scans, args.public
    )

    # Outside the folder, so the explorer never scans its own answer key.
    manifest = args.out.with_name(f"{args.out.name}.manifest.json")
    manifest.write_text(json.dumps([entry.model_dump(mode="json") for entry in entries], indent=2))

    for category, n in sorted(Counter(entry.category for entry in entries).items()):
        print(f"{n:4} {category}")
    print(f"{sum(entry.duplicate_of is not None for entry in entries):4} of those are duplicates")
    print(f"{len(entries)} items in {args.out}, labels in {manifest}")


if __name__ == "__main__":
    main()
