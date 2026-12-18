"""What a fake document says. How it looks on disk lives in render.py."""

from collections.abc import Sequence
from datetime import datetime

from faker import Faker
from pydantic import BaseModel, ConfigDict, Field

from evals.datasets.fake_downloads.types import ExpectedFields

# Stamped on every document, so nothing can pass for a real one.
WATERMARK = "SAMPLE · TEST DATA"


class Doc(BaseModel):
    """The text of one fake document, ready for any renderer."""

    model_config = ConfigDict(frozen=True)

    stem: str  # file name without extension, used by the pdf and eml formats
    title: str
    subtitle: str = ""
    rows: Sequence[tuple[str, ...]]  # usually (label, value); tables can have more columns
    header: tuple[str, ...] | None = None  # column names of the table rows, for csv
    footer: str = ""
    code: str | None = None  # data for a QR code or barcode, e.g. on a boarding pass
    paper_size: tuple[int, int] = (800, 1100)  # pixels in a jpg photo; an ID card is wide
    # The key details this doc prints, for the 3 types with fields; None for the rest.
    fields: ExpectedFields | None = Field(default=None, discriminator="type")


def doc_text(doc: Doc) -> str:
    """The text a reader sees on the rendered page, one line each, top to bottom.

    Title, subtitle, each row with its cells joined by a space, footer, then the watermark.
    Empty parts are left out. Used as the expected text for PDFs, screenshots and paper photos.
    """
    lines = [doc.title, doc.subtitle]
    lines += [" ".join(cell for cell in row if cell) for row in doc.rows]
    lines += [doc.footer, WATERMARK]
    return "\n".join(line for line in lines if line)


def screenshot(fake: Faker, when: datetime) -> Doc:
    """A window from some app: a chat, a settings page or an error."""
    kind = fake.random_element(["chat", "settings", "error"])
    if kind == "chat":
        people = [fake.first_name(), fake.first_name()]
        rows = [(fake.random_element(people), fake.sentence()) for _ in range(6)]
        return Doc(stem="chat", title=f"Messages: {people[1]}", rows=rows)
    if kind == "settings":
        rows = [
            ("Wi-Fi", fake.random_element(["On", "Off"])),
            ("Network", f"{fake.last_name()}-Home"),
            ("Bluetooth", fake.random_element(["On", "Off"])),
            ("Display", fake.random_element(["Light", "Dark", "Auto"])),
            ("Updated", f"{when:%b %d, %Y}"),
        ]
        return Doc(stem="settings", title="System Settings", rows=rows)
    app = fake.random_element(["Finder", "Installer", "Disk Utility", "Mail"])
    return Doc(
        stem="error",
        title=app,
        subtitle="Something went wrong",
        rows=[("", fake.sentence(nb_words=12)), ("Error code", str(fake.random_int(-50, -1)))],
    )
