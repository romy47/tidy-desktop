"""Content fingerprints for files."""

import hashlib
from pathlib import Path

CHUNK_SIZE = 1024 * 1024  # read 1 MB at a time, so a 4 GB video never sits in memory at once


def hash_file(path: Path) -> str:
    """SHA-256 of the file's bytes, as 64 lowercase hex characters. Same bytes, same hash."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()
