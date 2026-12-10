"""What a fake document says. How it looks on disk lives in render.py."""

from datetime import datetime

from faker import Faker
from pydantic import BaseModel, ConfigDict

# Made-up names, so nothing looks like it came from a real company.
AIRLINES = ["Example Air", "Sample Airways", "Placeholder Airlines", "Fictional Jet"]
AIRPORTS = ["YVR", "YYZ", "JFK", "LHR", "CDG", "LIS", "NRT", "SFO", "DXB", "SYD"]
PAID_WITH = "VISA **** 4242 (test card)"
ITEMS = [
    "Coffee beans", "USB-C cable", "Notebook", "Phone case", "Desk lamp", "Water bottle",
    "Headphones", "T-shirt", "Batteries", "Plant pot", "Sandwich", "Paper towels",
]  # fmt: skip


class Doc(BaseModel):
    """The text of one fake document, ready for any renderer."""

    model_config = ConfigDict(frozen=True)

    stem: str  # file name without extension, used by the pdf and eml formats
    title: str
    subtitle: str = ""
    rows: list[tuple[str, str]]
    footer: str = ""
    code: str | None = None  # data for a QR code or barcode, e.g. on a boarding pass


def receipt(fake: Faker, when: datetime) -> Doc:
    """A shop receipt with a few items and a total."""
    store = fake.company()
    order = fake.random_int(10000, 99999)
    items = [
        (name, round(fake.random.uniform(2, 80), 2))
        for name in fake.random.sample(ITEMS, fake.random_int(2, 5))
    ]
    subtotal = sum(price for _, price in items)
    tax = round(subtotal * 0.12, 2)
    rows = [(name, f"${price:.2f}") for name, price in items]
    rows += [
        ("Subtotal", f"${subtotal:.2f}"),
        ("Tax", f"${tax:.2f}"),
        ("Total", f"${subtotal + tax:.2f}"),
        ("Paid with", PAID_WITH),
    ]
    return Doc(
        stem=f"Receipt-{order}",
        title="Receipt",
        subtitle=store,
        rows=rows,
        footer=f"Order #{order} · {when:%b %d, %Y %H:%M}",
    )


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
