"""The command line."""

import sys
from pathlib import Path

import pytest

from evals.classification.__main__ import build_parser, main
from evals.datasets.fake_downloads.generate import generate
from tests.evals.classification.test_report import STARTED


def test_defaults_run_the_free_baseline() -> None:
    args = build_parser().parse_args([])
    assert args.classifier == "always_other"


def test_unknown_classifier_is_refused() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--classifier", "gpt"])


def test_main_runs_on_generated_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "fake_downloads"
    entries = generate(root, count=25, seed=7, now=STARTED, scans=2)
    manifest = tmp_path / "fake_downloads.manifest.json"
    manifest.write_text("[" + ",".join(e.model_dump_json() for e in entries) + "]")
    out = tmp_path / "results"
    monkeypatch.setattr(
        sys, "argv", ["eval", "--fake-downloads", str(root), "--out", str(out), "--label", "t"]
    )
    main()
    assert "Classification eval: t" in capsys.readouterr().out
    assert len(list(out.glob("*-t.md"))) == 1


def test_main_explains_a_missing_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["eval", "--fake-downloads", str(tmp_path / "nope")])
    with pytest.raises(SystemExit, match="make fake-files"):
        main()
