"""Travel documents: boarding passes, hotel and car bookings, and event tickets."""

from datetime import datetime, timedelta

from faker import Faker

from evals.datasets.fake_downloads.content import Doc
from evals.datasets.fake_downloads.money import money
from evals.datasets.fake_downloads.types import ExpectedTravel, TravelKind

# Made-up names, so nothing looks like it came from a real company.
AIRLINES = ["Example Air", "Sample Airways", "Placeholder Airlines", "Fictional Jet"]
AIRPORTS = ["YVR", "YYZ", "JFK", "LHR", "CDG", "LIS", "NRT", "SFO", "DXB", "SYD"]
HOTELS = ["Hotel Example", "The Sample Inn", "Placeholder Suites", "Fictional Grand Hotel"]
CAR_RENTALS = ["Example Car Rental", "Sample Rent-a-Car", "Placeholder Wheels"]
CARS = ["Compact (Toyota Corolla or similar)", "SUV (Ford Escape or similar)",
        "Economy (Kia Rio or similar)", "Minivan (Honda Odyssey or similar)"]  # fmt: skip
VENUES = ["Example Arena", "Sample Concert Hall", "Placeholder Stadium", "The Fictional Theatre"]
EVENTS = [
    "Live in Concert",
    "Comedy Night",
    "Championship Final",
    "Musical Theatre",
    "Film Festival",
]


def _booking_ref(fake: Faker) -> str:
    """Six letters and digits with no look-alikes such as O and 0."""
    return fake.bothify("??????", letters="ABCDEFGHJKLMNPQRSTUVWXYZ23456789")


def at(day: datetime, hour: int) -> datetime:
    """That day at a whole hour, e.g. a hotel's 3:00 PM check-in."""
    return day.replace(hour=hour, minute=0, second=0, microsecond=0)


def boarding_pass(fake: Faker, when: datetime) -> Doc:
    """A boarding pass with a scannable-looking code."""
    airline = fake.random_element(AIRLINES)
    origin, destination = fake.random.sample(AIRPORTS, 2)
    passenger = fake.name().upper()
    flight = f"{airline[:2].upper()}{fake.random_int(100, 999)}"
    booking = _booking_ref(fake)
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
        fields=ExpectedTravel(
            kind=TravelKind.FLIGHT,
            provider=airline,
            reference=booking,
            starts_at=when.replace(second=0, microsecond=0),  # date and boarding time
        ),
    )


def hotel_booking(fake: Faker, when: datetime) -> Doc:
    """A hotel confirmation with dates, room and price."""
    hotel = fake.random_element(HOTELS)
    nights = fake.random_int(1, 7)
    rate = round(fake.random.uniform(90, 400), 2)
    ref = _booking_ref(fake)
    return Doc(
        stem=f"Hotel_Confirmation_{ref}",
        title="Booking confirmation",
        subtitle=f"{hotel}, {fake.city()}",
        rows=[
            ("Guest", fake.name()),
            ("Confirmation", ref),
            ("Check-in", f"{when:%a %b %d, %Y} from 3:00 PM"),
            ("Check-out", f"{when + timedelta(days=nights):%a %b %d, %Y} by 11:00 AM"),
            ("Room", fake.random_element(["King room", "Two queen beds", "Studio suite"])),
            ("Nights", str(nights)),
            ("Total", f"${nights * rate:,.2f}"),
        ],
        footer="Free cancellation until 48 hours before check-in",
        fields=ExpectedTravel(
            kind=TravelKind.HOTEL,
            provider=hotel,
            reference=ref,
            starts_at=at(when, 15),  # "from 3:00 PM"
            ends_at=at(when + timedelta(days=nights), 11),  # "by 11:00 AM"
            total=money(nights * rate),
            currency="USD",
        ),
    )


def car_rental(fake: Faker, when: datetime) -> Doc:
    """A car rental reservation with pick-up and drop-off."""
    company = fake.random_element(CAR_RENTALS)
    airport = fake.random_element(AIRPORTS)
    days = fake.random_int(2, 10)
    ref = _booking_ref(fake)
    # Drawn in the same order as before, so the same seed still makes the same files.
    driver, car = fake.name(), fake.random_element(CARS)
    total = days * fake.random.uniform(35, 110)
    pick_up = when.replace(second=0, microsecond=0)  # printed to the minute
    drop_off = pick_up + timedelta(days=days)
    return Doc(
        stem=f"Car_Rental_{ref}",
        title="Your reservation",
        subtitle=company,
        rows=[
            ("Driver", driver),
            ("Reservation", ref),
            ("Pick-up", f"{airport} airport, {pick_up:%b %d, %Y %H:%M}"),
            ("Drop-off", f"{airport} airport, {drop_off:%b %d, %Y %H:%M}"),
            ("Car", car),
            ("Estimated total", f"${total:,.2f}"),
        ],
        footer="Bring your driver's licence and the card used to book",
        fields=ExpectedTravel(
            kind=TravelKind.CAR,
            provider=company,
            reference=ref,
            starts_at=pick_up,
            ends_at=drop_off,
            total=money(total),
            currency="USD",
        ),
    )


def event_ticket(fake: Faker, when: datetime) -> Doc:
    """A concert, show or game ticket with a code to scan at the door."""
    venue = fake.random_element(VENUES)
    event = f"{fake.last_name()} {fake.random_element(EVENTS)}"
    ticket = fake.numerify("##########")
    section, row, seat = (
        fake.random_int(100, 330),
        fake.random_element("ABCDEFGHJK"),
        fake.random_int(1, 30),
    )
    return Doc(
        stem=f"Ticket_{ticket}",
        title=event,
        subtitle=venue,
        rows=[
            ("Date", f"{when:%a %b %d, %Y}"),
            ("Doors", f"{when:%H}:{30 if when.minute >= 30 else 0:02d}"),  # on the half hour
            ("Section", str(section)),
            ("Row", row),
            ("Seat", str(seat)),
            ("Ticket no.", ticket),
        ],
        footer="One entry per ticket. Screenshots may not be accepted.",
        code=f"TKT-{ticket}-{section}{row}{seat}",
    )
