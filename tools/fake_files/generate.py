"""Fill a folder with fake files and return a label for each one."""

import os
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker
from pydantic import BaseModel, ConfigDict

from tools.fake_files.categories import CATEGORIES
from tools.fake_files.render import render

FOLDER_NAMES = [
    "Old Stuff", "Taxes 2024", "Trip to Lisbon", "untitled folder", "Work",
    "Archive", "Backup", "Misc", "Photos to sort", "From old laptop",
]  # fmt: skip


class ManifestEntry(BaseModel):
    """The right answer for one generated file or folder."""

    model_config = ConfigDict(frozen=True)

    path: str  # relative to the output folder; folders end with "/"
    category: str
    format: str


def generate(out_dir: Path, count: int, seed: int, now: datetime) -> list[ManifestEntry]:
    """Write count top-level items into out_dir, cycling through every category."""
    if out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError(f"{out_dir} is not empty; pick a new folder")
    out_dir.mkdir(parents=True, exist_ok=True)
    fake = Faker()
    fake.seed_instance(seed)  # same seed, same files

    names = list(CATEGORIES)
    entries: list[ManifestEntry] = []
    for i in range(count):
        entries += make_item(fake, out_dir, out_dir, names[i % len(names)], now)
    return entries


def make_item(
    fake: Faker, root: Path, folder: Path, category: str, now: datetime
) -> list[ManifestEntry]:
    """Write one item of the category into folder, in one of its formats."""
    spec = CATEGORIES[category]
    fmt = fake.random_element(spec["formats"])
    if fmt == "folder":
        return make_nested_folder(fake, root, folder, now)

    when = now - timedelta(seconds=fake.random_int(0, 365 * 24 * 3600))
    if "content" in spec:
        doc = spec["content"](fake, when)
        path = unique_path(folder / file_name(fake, fmt, when, doc.stem))
        render(doc, path, fmt, when, fake.random)
    elif "writer" in spec:
        path = unique_path(folder / file_name(fake, fmt, when, category))
        spec["writer"](fake, path, fmt, when)
    else:
        raise ValueError(f"{category} has no content or writer")

    os.utime(path, (when.timestamp(), when.timestamp()))  # file dates match the content
    return [ManifestEntry(path=path.relative_to(root).as_posix(), category=category, format=fmt)]


def make_nested_folder(fake: Faker, root: Path, folder: Path, now: datetime) -> list[ManifestEntry]:
    """A few folders inside each other, with some files at every level."""
    names = fake.random.sample(FOLDER_NAMES, fake.random_int(2, 3))
    levels = [unique_path(folder / names[0])]
    for name in names[1:]:
        levels.append(levels[-1] / name)

    top = levels[0].relative_to(root).as_posix()
    entries = [ManifestEntry(path=f"{top}/", category="nested_folder", format="folder")]
    file_categories = [name for name, spec in CATEGORIES.items() if "folder" not in spec["formats"]]
    for level in levels:
        level.mkdir(parents=True, exist_ok=True)
        for _ in range(fake.random_int(1, 2)):
            entries += make_item(fake, root, level, fake.random_element(file_categories), now)
    return entries


def file_name(fake: Faker, fmt: str, when: datetime, stem: str) -> str:
    """Name the file the way the app that made it would."""
    if fmt == "png":
        return f"Screenshot {when:%Y-%m-%d} at {when:%H.%M.%S}.png"  # macOS style
    if fmt == "jpg":
        return f"IMG_{fake.random_int(1000, 9999)}.jpg"  # phone camera style
    return f"{stem}.{fmt}"


def unique_path(path: Path) -> Path:
    """Add " (1)", " (2)"... like a browser does when the name is taken."""
    n = 1
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate
