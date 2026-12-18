"""Money documents: receipts, invoices, bills, statements and payslips."""

from datetime import datetime, timedelta
from decimal import Decimal

from faker import Faker

from evals.datasets.fake_downloads.content import Doc
from evals.datasets.fake_downloads.types import ExpectedInvoice, ExpectedReceipt

PAID_WITH = "VISA **** 4242 (test card)"
ITEMS = [
    "Coffee beans", "USB-C cable", "Notebook", "Phone case", "Desk lamp", "Water bottle",
    "Headphones", "T-shirt", "Batteries", "Plant pot", "Sandwich", "Paper towels",
]  # fmt: skip
UTILITIES = {
    "Sample Power & Light": ("kWh", 0.14),
    "Example Water Co.": ("m3", 2.10),
    "Placeholder Gas": ("GJ", 6.50),
    "Fictional Telecom": ("GB", 1.25),
}
BANKS = ["Example Bank", "Sample Credit Union", "Placeholder Savings"]
MERCHANTS = [
    "Grocery store", "Coffee shop", "Gas station", "Online order", "Pharmacy", "Restaurant",
    "Streaming service", "Bookstore", "Transit pass", "Hardware store",
]  # fmt: skip
JOBS = ["Software Developer", "Data Analyst", "Barista", "Nurse", "Designer", "Accountant"]


def money(amount: float) -> Decimal:
    """An amount as printed, to the cent, so it compares exactly with the page."""
    return Decimal(f"{amount:.2f}")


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
        fields=ExpectedReceipt(
            merchant=store,
            total=money(subtotal + tax),
            currency="USD",
            purchased_at=when.replace(second=0, microsecond=0),  # the footer shows minutes
        ),
    )


def invoice(fake: Faker, when: datetime) -> Doc:
    """An invoice from one business to another, with quantities and a due date."""
    seller, buyer = fake.company(), fake.company()
    number = f"INV-{when:%Y}-{fake.random_int(1, 9999):04d}"
    services = ["Consulting", "Design work", "Hosting", "Support plan", "Training", "Licenses"]
    rows: list[tuple[str, ...]] = [("Bill to", buyer), ("Invoice no.", number), ("", "")]
    rows.append(("Item", "Qty", "Amount"))
    total = 0.0
    for name in fake.random.sample(services, fake.random_int(1, 4)):
        qty = fake.random_int(1, 20)
        amount = round(qty * fake.random.uniform(20, 150), 2)
        total += amount
        rows.append((name, str(qty), f"${amount:,.2f}"))
    rows += [("", "", ""), ("Total due", "", f"${total:,.2f}")]
    return Doc(
        stem=f"Invoice-{number}",
        title="Invoice",
        subtitle=seller,
        rows=rows,
        footer=f"Issued {when:%b %d, %Y} · Due {when + timedelta(days=30):%b %d, %Y}",
        fields=ExpectedInvoice(
            issuer=seller,
            number=number,
            total=money(total),
            currency="USD",
            issued=when.date(),
            due=(when + timedelta(days=30)).date(),
        ),
    )


def utility_bill(fake: Faker, when: datetime) -> Doc:
    """A monthly power, water, gas or phone bill."""
    provider = fake.random_element(list(UTILITIES))
    unit, price = UTILITIES[provider]
    usage = fake.random_int(20, 900)
    start = when - timedelta(days=30)
    account = fake.numerify("TEST-####-####")
    due = when + timedelta(days=21)
    return Doc(
        stem=f"{provider.split()[1]}_Bill_{when:%b_%Y}",
        title="Your bill",
        subtitle=provider,
        rows=[
            ("Account no.", account),
            ("Service address", fake.street_address()),
            ("Billing period", f"{start:%b %d} - {when:%b %d, %Y}"),
            ("Usage", f"{usage} {unit}"),
            ("Amount due", f"${usage * price:,.2f}"),
            ("Due date", f"{due:%b %d, %Y}"),
        ],
        footer="Pay online or set up automatic payments",
        # A bill prints a billing period, not an issue date, so issued stays None.
        fields=ExpectedInvoice(
            issuer=provider,
            number=account,
            total=money(usage * price),
            currency="USD",
            due=due.date(),
        ),
    )


def bank_statement(fake: Faker, when: datetime) -> Doc:
    """A month of bank transactions, with opening and closing balances."""
    bank = fake.random_element(BANKS)
    balance = round(fake.random.uniform(500, 8000), 2)
    opening = balance
    transactions: list[tuple[str, ...]] = []
    day = when - timedelta(days=30)
    for _ in range(8):
        day += timedelta(days=fake.random_int(1, 4))
        amount = round(-fake.random.uniform(4, 180), 2)
        if fake.random.random() < 0.15:
            merchant, amount = "Payroll deposit", round(fake.random.uniform(1500, 3500), 2)
        else:
            merchant = fake.random_element(MERCHANTS)
        balance += amount
        transactions.append(
            (f"{day:%Y-%m-%d}", merchant, f"{amount:.2f}")
        )  # plain, like a bank export
    return Doc(
        stem=f"eStatement_{when:%Y-%m}",
        title="Account statement",
        subtitle=bank,
        rows=[
            ("Account", f"Chequing ****{fake.random_int(1000, 9999)}"),
            ("Opening balance", f"${opening:,.2f}"),
            ("Date", "Description", "Amount"),
            *transactions,
            ("Closing balance", f"${balance:,.2f}"),
        ],
        header=("Date", "Description", "Amount"),
        footer=f"Statement period ending {when:%b %d, %Y}",
    )


def payslip(fake: Faker, when: datetime) -> Doc:
    """A pay stub with gross pay, deductions and net pay."""
    employer = fake.company()
    gross = round(fake.random.uniform(1800, 6000), 2)
    tax, pension = round(gross * 0.2, 2), round(gross * 0.05, 2)
    return Doc(
        stem=f"Payslip_{when:%Y_%m}",
        title="Pay statement",
        subtitle=employer,
        rows=[
            ("Employee", fake.name()),
            ("Employee ID", fake.numerify("TEST-#####")),
            ("Job title", fake.random_element(JOBS)),
            ("Pay period", f"{when - timedelta(days=14):%b %d} - {when:%b %d, %Y}"),
            ("Gross pay", f"${gross:,.2f}"),
            ("Income tax", f"-${tax:,.2f}"),
            ("Pension", f"-${pension:,.2f}"),
            ("Net pay", f"${gross - tax - pension:,.2f}"),
        ],
        footer="Deposited to account ****0000 (test account)",
    )
