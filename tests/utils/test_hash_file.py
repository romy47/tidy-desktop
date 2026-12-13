import hashlib
from pathlib import Path

import pytest

from tidy_desktop.utils import hash_file as hash_file_module
from tidy_desktop.utils.hash_file import hash_file


def test_matches_hashlib(tmp_path: Path) -> None:
    file = tmp_path / "a.txt"
    file.write_bytes(b"hello")

    assert hash_file(file) == hashlib.sha256(b"hello").hexdigest()


def test_reads_in_chunks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hash_file_module, "CHUNK_SIZE", 3)  # forces several reads for 10 bytes
    file = tmp_path / "a.bin"
    file.write_bytes(b"0123456789")

    assert hash_file(file) == hashlib.sha256(b"0123456789").hexdigest()


def test_same_content_same_hash_regardless_of_name(tmp_path: Path) -> None:
    (tmp_path / "a.pdf").write_bytes(b"same")
    (tmp_path / "copy of a.pdf").write_bytes(b"same")

    assert hash_file(tmp_path / "a.pdf") == hash_file(tmp_path / "copy of a.pdf")
