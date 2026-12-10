"""File tricks behind the clutter categories: packing, truncating and copy names."""

import tarfile
import zipfile
from pathlib import Path

import py7zr
from faker import Faker

ARCHIVE_SUFFIXES = [".tar.gz", ".zip", ".7z"]


def split_name(name: str) -> tuple[str, str]:
    """Split "photos.tar.gz" into ("photos", ".tar.gz"), keeping two-part suffixes whole."""
    for suffix in ARCHIVE_SUFFIXES:
        if name.endswith(suffix):
            return name.removesuffix(suffix), suffix
    path = Path(name)
    return path.stem, path.suffix


def pack(folder: Path, dest: Path, fmt: str) -> None:
    """Pack folder into an archive at dest, with the folder itself at the top."""
    if fmt == "zip":
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.rglob("*")):
                archive.write(path, path.relative_to(folder.parent))
    elif fmt == "tar.gz":
        with tarfile.open(dest, "w:gz") as archive:
            archive.add(folder, arcname=folder.name)
    elif fmt == "7z":
        with py7zr.SevenZipFile(dest, "w") as archive:
            archive.writeall(folder, arcname=folder.name)
    else:
        raise ValueError(f"no packer for format {fmt!r}")


def truncate_copy(source: Path, dest: Path, fraction: float) -> None:
    """Copy only the first part of source, like a download that stopped halfway."""
    data = source.read_bytes()
    dest.write_bytes(data[: int(len(data) * fraction)])


def partial_name(fake: Faker, name: str, fmt: str) -> str:
    """Chrome writes "Unconfirmed 123456.crdownload" or "name.crdownload", Firefox "name.part"."""
    if fmt == "crdownload" and fake.random.random() < 0.5:
        return f"Unconfirmed {fake.random_int(100000, 999999)}.crdownload"
    return f"{name}.{fmt}"


def duplicate_name(fake: Faker, name: str) -> str:
    """The name a copy gets from a browser, Finder or Google Drive."""
    stem, suffix = split_name(name)
    return fake.random_element(
        [f"{stem} (1){suffix}", f"{stem} copy{suffix}", f"Copy of {stem}{suffix}"]
    )
