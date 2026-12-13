"""Decides which paths the watcher skips."""

from pathlib import PurePath

# Browsers write a download under a temporary name and rename it when it's done. The rename
# shows up as a "moved" event for the finished name, so skipping these loses nothing.
PARTIAL_DOWNLOAD_SUFFIXES = frozenset({".crdownload", ".part", ".download", ".partial", ".tmp"})


def should_ignore(path: str | PurePath) -> bool:
    """True for partial downloads, hidden files (.DS_Store) and Office lock files (~$a.docx)."""
    name = PurePath(path).name
    return (
        name.startswith(".")
        or name.startswith("~$")
        or PurePath(name).suffix.lower() in PARTIAL_DOWNLOAD_SUFFIXES
    )
