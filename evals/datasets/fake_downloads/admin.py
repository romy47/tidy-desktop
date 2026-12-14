"""Life admin: ID scans, tax forms, contracts, calendar invites and contact cards."""

from datetime import datetime, timedelta

from faker import Faker

from evals.datasets.fake_downloads.content import Doc

# A made-up country, so no scan can pass for a real government document.
COUNTRY = "Republic of Sampleland"
MEETINGS = [
    "Dentist appointment",
    "Team sync",
    "Coffee with",
    "Interview",
    "Parent-teacher meeting",
]


def id_scan(fake: Faker, when: datetime) -> Doc:
    """A scanned driver's licence or passport, clearly marked as a specimen."""
    kind = fake.random_element(["DRIVER'S LICENCE", "PASSPORT"])
    born = when - timedelta(days=365 * fake.random_int(19, 70) + fake.random_int(0, 364))
    return Doc(
        stem=fake.random_element(
            [f"Scan {when:%Y-%m-%d}", "passport scan", "ID_front", "scan0001"]
        ),
        title=kind,
        subtitle=f"{COUNTRY} · SPECIMEN",
        rows=[
            ("Surname", fake.last_name().upper()),
            ("Given names", fake.first_name().upper()),
            ("Date of birth", f"{born:%d %b %Y}"),
            ("Number", fake.bothify("TEST######")),
            ("Issued", f"{when:%d %b %Y}"),
            ("Expires", f"{when + timedelta(days=365 * 10):%d %b %Y}"),
        ],
        footer="SPECIMEN - NOT A VALID IDENTITY DOCUMENT",
        paper_size=(1012, 640),  # a card is 85.6 x 54 mm
    )


def tax_form(fake: Faker, when: datetime) -> Doc:
    """A year-end wage and tax slip, like a W-2 or a T4."""
    year = when.year - 1  # slips arrive early in the year, for the year before
    form, title = fake.random_element(
        [("W-2", "Wage and Tax Statement"), ("T4", "Statement of Remuneration Paid")]
    )
    wages = round(fake.random.uniform(30000, 120000), 2)
    return Doc(
        stem=fake.random_element([f"{form}_{year}", f"{year} {form}", f"tax_slip_{year}"]),
        title=f"{form} {title} {year}",
        subtitle=fake.company(),
        rows=[
            ("Employee", fake.name()),
            ("Taxpayer number", "000-00-0000 (test)"),
            ("Wages", f"${wages:,.2f}"),
            ("Income tax withheld", f"${wages * 0.18:,.2f}"),
            ("Pension contributions", f"${wages * 0.05:,.2f}"),
            ("Tax year", str(year)),
        ],
        footer="Employer and employee details are fictional.",
    )


def contract(fake: Faker, when: datetime) -> Doc:
    """A rental lease or an employment agreement, with terms and signatures."""
    landlord, tenant = fake.name(), fake.name()
    if fake.random.random() < 0.5:
        return Doc(
            stem=fake.random_element(["Lease Agreement", "lease_signed", "Rental agreement final"]),
            title="Residential Lease Agreement",
            subtitle=fake.street_address(),
            rows=[
                ("Landlord", landlord),
                ("Tenant", tenant),
                ("Start date", f"{when:%B %d, %Y}"),
                ("Term", "12 months"),
                ("Monthly rent", f"${fake.random_int(9, 40) * 100:,}.00"),
                ("Deposit", "One month's rent"),
                ("", "The tenant agrees to keep the unit clean and pay rent on the 1st."),
                ("Signed", f"{landlord}, {tenant}"),
            ],
        )
    company = fake.company()
    return Doc(
        stem=fake.random_element(["Offer letter", "Employment Agreement", "contract_signed"]),
        title="Employment Agreement",
        subtitle=company,
        rows=[
            ("Employee", tenant),
            ("Position", fake.random_element(["Analyst", "Developer", "Designer", "Coordinator"])),
            ("Start date", f"{when:%B %d, %Y}"),
            ("Salary", f"${fake.random_int(45, 140)},000 per year"),
            ("", "Either party may end this agreement with two weeks' written notice."),
            ("Signed", f"{tenant}, for {company}"),
        ],
    )


def calendar_invite(fake: Faker, when: datetime) -> Doc:
    """A meeting invite, as an .ics file or the email that carries it."""
    meeting = fake.random_element(MEETINGS)
    if meeting == "Coffee with":
        meeting = f"Coffee with {fake.first_name()}"
    return Doc(
        stem="invite",  # what Gmail and Outlook call every attached invite
        title=meeting,
        subtitle=fake.name(),  # the organiser
        rows=[
            ("When", f"{when:%a %b %d, %Y %H:%M}"),
            ("Where", fake.random_element(["Video call", fake.street_address(), "Room 4B"])),
            ("", fake.sentence(nb_words=10)),
        ],
    )


def contact_card(fake: Faker, when: datetime) -> Doc:
    """A contact shared from a phone, as a .vcf file."""
    first, last = fake.first_name(), fake.last_name()
    return Doc(
        stem=fake.random_element([f"{first} {last}", "contact", f"{first}"]),
        title=f"{first} {last}",
        subtitle=fake.company(),
        rows=[
            ("Phone", fake.numerify("555-01##")),  # 555-01xx numbers are reserved for fiction
            ("Email", f"{first.lower()}@example.com"),
            ("Address", fake.street_address()),
        ],
    )
