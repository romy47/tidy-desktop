import pytest

from tidy_desktop.watcher.filters import should_ignore


@pytest.mark.parametrize(
    "name",
    ["report.pdf.crdownload", "movie.mp4.part", "SETUP.PART", "photo.jpg.download", ".DS_Store"]
    + ["~$budget.xlsx", "x.tmp"],
)
def test_ignores_partial_hidden_and_lock_files(name: str) -> None:
    assert should_ignore(f"/Users/me/Downloads/{name}")


@pytest.mark.parametrize("name", ["report.pdf", "Makefile", "archive.tar.gz", "part.txt"])
def test_keeps_normal_files(name: str) -> None:
    assert not should_ignore(f"/Users/me/Downloads/{name}")
