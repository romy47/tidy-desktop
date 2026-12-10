"""What a fake document says. How it looks on disk lives in render.py."""

from collections.abc import Sequence
from datetime import datetime

from faker import Faker
from pydantic import BaseModel, ConfigDict

# Made-up names, so nothing looks like it came from a real company.
AIRLINES = ["Example Air", "Sample Airways", "Placeholder Airlines", "Fictional Jet"]
AIRPORTS = ["YVR", "YYZ", "JFK", "LHR", "CDG", "LIS", "NRT", "SFO", "DXB", "SYD"]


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


def boarding_pass(fake: Faker, when: datetime) -> Doc:
    """A boarding pass with a scannable-looking code."""
    airline = fake.random_element(AIRLINES)
    origin, destination = fake.random.sample(AIRPORTS, 2)
    passenger = fake.name().upper()
    flight = f"{airline[:2].upper()}{fake.random_int(100, 999)}"
    booking = fake.bothify("??????", letters="ABCDEFGHJKLMNPQRSTUVWXYZ")
    seat = f"{fake.random_int(1, 40)}{fake.random_element('ABCDEF')}"
    return Doc(
        stem=f"BoardingPass_{booking}",
        title="Boarding Pass",
        subtitle=airline,
        rows=[
            ("Passenger", passenger),
            ("Flight", flight),
            ("From", origin),
            ("To", destination),
            ("Date", f"{when:%d %b %Y}"),
            ("Boarding", f"{when:%H:%M}"),
            ("Gate", f"{fake.random_element('ABCDE')}{fake.random_int(1, 40)}"),
            ("Seat", seat),
            ("Booking ref", booking),
        ],
        footer="Gate closes 20 minutes before departure",
        code=f"M1{passenger.replace(' ', '/')} E{booking} {origin}{destination}{flight} {seat}",
    )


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
