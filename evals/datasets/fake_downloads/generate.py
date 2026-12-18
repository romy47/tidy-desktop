"""Fill a folder with fake files and return a label for each one."""

import os
import shutil
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from faker import Faker
from PIL import Image

from evals.datasets.fake_downloads.categories import CATEGORIES
from evals.datasets.fake_downloads.clutter import (
    duplicate_name,
    pack,
    partial_name,
    split_name,
    truncate_copy,
)
from evals.datasets.fake_downloads.content import Doc, doc_text
from evals.datasets.fake_downloads.doc_types import doc_type_for
from evals.datasets.fake_downloads.render import render, render_scanned_pdf
from evals.datasets.fake_downloads.types import DatasetName, Expected, ManifestEntry
from evals.datasets.public.download import load_cached

FOLDER_NAMES = [
    "Old Stuff", "Taxes 2024", "Trip to Lisbon", "untitled folder", "Work",
    "Archive", "Backup", "Misc", "Photos to sort", "From old laptop",
]  # fmt: skip
ARCHIVE_NAMES = ["Archive", "documents", "files", "project-export", "scans", "download"]


def generate(
    out_dir: Path,
    count: int,
    seed: int,
    now: datetime,
    duplicates: float = 0.1,
    scans: int = 20,
    public_dir: Path | None = None,
) -> list[ManifestEntry]:
    """Write count top-level items into out_dir, cycling through every category.

    Then copy a share of the top-level files (duplicates=0.1 is about one in ten), add an
    image-only scan of up to scans of the top-level text PDFs, and mix in every public sample
    make eval-data saved in public_dir.
    """
    if out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError(f"{out_dir} is not empty; pick a new folder")
    out_dir.mkdir(parents=True, exist_ok=True)
    fake = Faker()
    fake.seed_instance(seed)  # same seed, same files

    names = list(CATEGORIES)
    entries: list[ManifestEntry] = []
    for i in range(count):
        entries += make_item(fake, out_dir, out_dir, names[i % len(names)], now)
    entries += make_duplicates(fake, out_dir, entries, round(count * duplicates))
    entries += make_scanned_twins(fake, out_dir, entries, scans)
    if public_dir is not None:
        entries += mix_in_public(fake, out_dir, public_dir, now)
    # Every builder's entries get their right type here, so a new builder can't forget it.
    return [
        entry.model_copy(update={"doc_type": doc_type_for(entry.category)}) for entry in entries
    ]


def make_item(
    fake: Faker, root: Path, folder: Path, category: str, now: datetime
) -> list[ManifestEntry]:
    """Write one item of the category into folder, in one of its formats."""
    spec = CATEGORIES[category]
    fmt = fake.random_element(spec["formats"])
    if category in BUILDERS:
        return BUILDERS[category](fake, root, folder, fmt, now)

    when = random_date(fake, now)
    if "content" in spec:
        doc = spec["content"](fake, when)
        path = unique_path(folder / file_name(fake, fmt, when, doc.stem))
        render(doc, path, fmt, when, fake.random)
        expected = expected_text(doc, fmt)
        if doc.fields is not None:  # an email or docx has fields even with no text to OCR
            expected = (expected or Expected()).model_copy(update={"fields": doc.fields})
    elif "writer" in spec:
        path = unique_path(folder / file_name(fake, fmt, when, category))
        expected = spec["writer"](fake, path, fmt, when)
    else:
        raise ValueError(f"{category} has no content, writer or builder")

    os.utime(path, (when.timestamp(), when.timestamp()))  # file dates match the content
    relative = path.relative_to(root).as_posix()
    return [ManifestEntry(path=relative, category=category, format=fmt, expected=expected)]


def expected_text(doc: Doc, fmt: str) -> Expected | None:
    """The text a reader sees in a PDF, screenshot or paper photo. None for other formats."""
    if fmt in ("pdf", "jpg"):
        return Expected(text=doc_text(doc))
    if fmt == "png":
        return Expected(text=f"{doc.title}\n{doc_text(doc)}")  # the window bar shows the title too
    return None


def make_nested_folder(
    fake: Faker, root: Path, folder: Path, fmt: str, now: datetime
) -> list[ManifestEntry]:
    """A few folders inside each other, with some files at every level."""
    names = fake.random.sample(FOLDER_NAMES, fake.random_int(2, 3))
    levels = [unique_path(folder / names[0])]
    for name in names[1:]:
        levels.append(levels[-1] / name)

    top = levels[0].relative_to(root).as_posix()
    entries = [ManifestEntry(path=f"{top}/", category="nested_folder", format=fmt)]
    for level in levels:
        level.mkdir(parents=True, exist_ok=True)
        for _ in range(fake.random_int(1, 2)):
            entries += make_item(fake, root, level, fake.random_element(file_categories()), now)
    return entries


def make_archive(
    fake: Faker, root: Path, folder: Path, fmt: str, now: datetime
) -> list[ManifestEntry]:
    """A zip, tar.gz or 7z of a few fake files. Only the archive gets a label."""
    when = random_date(fake, now)
    stem = fake.random_element(ARCHIVE_NAMES)
    path = unique_path(folder / f"{stem}.{fmt}")
    with TemporaryDirectory() as tmp:
        inside = Path(tmp) / stem
        inside.mkdir()
        for _ in range(fake.random_int(2, 4)):
            make_item(fake, Path(tmp), inside, fake.random_element(file_categories()), now)
        pack(inside, path, fmt)
    os.utime(path, (when.timestamp(), when.timestamp()))
    return [ManifestEntry(path=path.relative_to(root).as_posix(), category="archive", format=fmt)]


def make_partial_download(
    fake: Faker, root: Path, folder: Path, fmt: str, now: datetime
) -> list[ManifestEntry]:
    """The first part of some fake file, left behind by a download that never finished."""
    with TemporaryDirectory() as tmp:
        [source] = make_item(
            fake, Path(tmp), Path(tmp), fake.random_element(file_categories()), now
        )
        source_path = Path(tmp) / source.path
        path = unique_path(folder / partial_name(fake, source_path.name, fmt))
        truncate_copy(source_path, path, fake.random.uniform(0.2, 0.8))
        shutil.copystat(source_path, path)  # keep the source's date
    relative = path.relative_to(root).as_posix()
    return [ManifestEntry(path=relative, category="partial_download", format=fmt)]


def make_duplicates(
    fake: Faker, root: Path, entries: list[ManifestEntry], count: int
) -> list[ManifestEntry]:
    """Copy some top-level files under names like "Receipt (1).pdf" or "Copy of notes.docx"."""
    originals = [e for e in entries if "/" not in e.path and e.category != "partial_download"]
    copies = []
    for original in fake.random.sample(originals, min(count, len(originals))):
        source = root / original.path
        path = unique_path(source.with_name(duplicate_name(fake, source.name)))
        shutil.copy2(source, path)  # copy2 keeps the date, as a real copy does
        copy = original.model_copy(update={"path": path.name, "duplicate_of": original.path})
        copies.append(copy)
    return copies


def make_scanned_twins(
    fake: Faker, root: Path, entries: list[ManifestEntry], count: int
) -> list[ManifestEntry]:
    """Print some top-level text PDFs and scan them back in, as "<name>_scanned.pdf".

    Each scan has no text layer, points back with scan_of and expects the same text.
    """
    originals = [
        e
        for e in entries
        if e.format == "pdf" and "/" not in e.path and e.duplicate_of is None and e.expected
    ]
    scans = []
    for original in fake.random.sample(originals, min(count, len(originals))):
        source = root / original.path
        path = source.with_name(f"{source.stem}_scanned.pdf")
        render_scanned_pdf(source, path, fake.random)
        shutil.copystat(source, path)
        scans.append(original.model_copy(update={"path": path.name, "scan_of": original.path}))
    return scans


def mix_in_public(fake: Faker, root: Path, public_dir: Path, now: datetime) -> list[ManifestEntry]:
    """Copy every downloaded public sample into root, named the way it would arrive.

    A CORD receipt or COCO photo becomes "IMG_1234.jpg", a Screen2Words screen a macOS-style
    "Screenshot ... .png", and an RVL-CDIP scan an image-only PDF. Each entry names its
    dataset and expects the sample's text and captions. Nothing when public_dir is empty.
    """
    entries = []
    for n, sample in enumerate(load_cached(public_dir), start=1):
        when = random_date(fake, now)
        fmt = PUBLIC_FORMATS[sample.dataset]
        name = f"Scan_{n:04}.pdf" if fmt == "pdf" else file_name(fake, fmt, when, sample.file)
        path = unique_path(root / name)
        with Image.open(public_dir / sample.dataset / sample.file) as image:
            image.convert("RGB").save(path, format="JPEG" if fmt == "jpg" else fmt.upper())
        os.utime(path, (when.timestamp(), when.timestamp()))
        expected = Expected(text=sample.text, captions=sample.captions)
        entries.append(
            ManifestEntry(
                path=path.name,
                category=sample.category,
                format=fmt,
                dataset=sample.dataset,
                expected=expected,
            )
        )
    return entries


# How each public dataset's files would land in Downloads.
PUBLIC_FORMATS = {
    DatasetName.CORD: "jpg",  # a phone photo of a receipt
    DatasetName.COCO: "jpg",
    DatasetName.SCREEN2WORDS: "png",
    DatasetName.RVL_CDIP: "pdf",  # an office scanner's output
}


# Categories that generate.py builds out of the other categories, instead of drawing them.
BUILDERS: dict[str, Callable[[Faker, Path, Path, str, datetime], list[ManifestEntry]]] = {
    "nested_folder": make_nested_folder,
    "archive": make_archive,
    "partial_download": make_partial_download,
}


def file_categories() -> list[str]:
    """Categories that make a single file, so builders can use them without looping."""
    return [name for name, spec in CATEGORIES.items() if "content" in spec or "writer" in spec]


def random_date(fake: Faker, now: datetime) -> datetime:
    """Some moment in the year before now."""
    return now - timedelta(seconds=fake.random_int(0, 365 * 24 * 3600))


def file_name(fake: Faker, fmt: str, when: datetime, stem: str) -> str:
    """Name the file the way the app that made it would."""
    if fmt == "png":
        return f"Screenshot {when:%Y-%m-%d} at {when:%H.%M.%S}.png"  # macOS style
    if fmt == "jpg":
        return f"IMG_{fake.random_int(1000, 9999)}.jpg"  # phone camera style
    return f"{stem}.{fmt}"


def unique_path(path: Path) -> Path:
    """Add " (1)", " (2)"... like a browser does when the name is taken."""
    stem, suffix = split_name(path.name)
    n = 1
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{stem} ({n}){suffix}")
        n += 1
    return candidate
