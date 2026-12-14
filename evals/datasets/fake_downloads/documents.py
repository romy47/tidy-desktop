"""Everyday documents: Word files, spreadsheets, slide decks and resumes."""

from datetime import datetime

from faker import Faker

from evals.datasets.fake_downloads.content import Doc

TOPICS = ["Website redesign", "Q3 marketing plan", "Office move", "Hiring", "Budget review"]
BUDGET_LINES = ["Rent", "Groceries", "Utilities", "Transport", "Phone", "Eating out", "Savings"]
SKILLS = ["Python", "SQL", "Excel", "Project management", "Figma", "Customer service", "Writing"]
ROLES = ["Software Developer", "Data Analyst", "Product Manager", "Designer", "Accountant",
         "Marketing Coordinator", "Sales Associate", "Office Manager"]  # fmt: skip
SCHOOLS = ["Example University", "Sample College", "Placeholder Institute of Technology"]

# TODO: Faker sentences are word salad. Real-sounding text, from phrase lists or the LLM client,
# would test whether the explorer understands content and not just layout.


def word_document(fake: Faker, when: datetime) -> Doc:
    """Meeting notes or a letter, the kind of thing people write in Word."""
    if fake.random.random() < 0.5:
        topic = fake.random_element(TOPICS)
        return Doc(
            stem=fake.random_element([f"Meeting notes {when:%Y-%m-%d}", f"{topic} notes", "Notes"]),
            title="Meeting notes",
            subtitle=topic,
            rows=[
                ("Date", f"{when:%B %d, %Y}"),
                ("Attendees", ", ".join(fake.first_name() for _ in range(4))),
                ("", fake.sentence(nb_words=14)),
                ("", fake.sentence(nb_words=12)),
                ("Action item", f"{fake.first_name()} to {fake.bs()}"),
                ("Action item", f"{fake.first_name()} to {fake.bs()}"),
            ],
        )
    company = fake.company()
    return Doc(
        stem=fake.random_element(["Letter", "Cover letter draft", "Document1", "letter_final_v2"]),
        title="Letter",
        subtitle=f"To the team at {company}",
        rows=[
            ("Date", f"{when:%B %d, %Y}"),
            ("", f"Dear {fake.name()},"),
            ("", fake.sentence(nb_words=14)),
            ("", fake.sentence(nb_words=16)),
            ("", "Kind regards,"),
            ("", fake.name()),
        ],
    )


def spreadsheet(fake: Faker, when: datetime) -> Doc:
    """A monthly budget with planned and actual spending per category."""
    rows: list[tuple[str, ...]] = []
    for line in fake.random.sample(BUDGET_LINES, 5):
        planned = fake.random_int(50, 1500)
        actual = round(planned * fake.random.uniform(0.7, 1.3), 2)
        rows.append((line, f"{planned:.2f}", f"{actual:.2f}"))
    return Doc(
        stem=fake.random_element([f"Budget {when:%B %Y}", f"budget_{when:%Y_%m}", "expenses"]),
        title="Monthly budget",
        subtitle=f"{when:%B %Y}",
        rows=[("Category", "Planned", "Actual"), *rows],
        header=("Category", "Planned", "Actual"),
    )


def slide_deck(fake: Faker, when: datetime) -> Doc:
    """A short presentation: a few headings, each with a few points."""
    topic = fake.random_element(TOPICS)
    rows = [
        (heading, fake.sentence(nb_words=8))
        for heading in ["Where we are", "Goals", "Plan", "Next steps"]
        for _ in range(3)
    ]
    return Doc(
        stem=fake.random_element([f"{topic} - final", f"{topic} v3", f"{topic} (draft)"]),
        title=topic,
        subtitle=f"{fake.company()} · {when:%B %Y}",
        rows=rows,
    )


def resume(fake: Faker, when: datetime) -> Doc:
    """A one-page resume with contact details, jobs, school and skills."""
    first, last = fake.first_name(), fake.last_name()
    start = when.year - fake.random_int(1, 4)
    return Doc(
        stem=fake.random_element([f"{first}_{last}_Resume", f"{first} {last} CV", "resume_2026"]),
        title=f"{first} {last}",
        subtitle=fake.random_element(ROLES),
        rows=[
            ("Email", f"{first.lower()}.{last.lower()}@example.com"),
            ("Phone", fake.numerify("555-01##")),  # 555-01xx numbers are reserved for fiction
            ("Summary", fake.sentence(nb_words=12)),
            ("Experience", f"{fake.random_element(ROLES)}, {fake.company()}, {start} - present"),
            (
                "Experience",
                f"{fake.random_element(ROLES)}, {fake.company()}, {start - 3} - {start}",
            ),
            ("Education", f"BSc, {fake.random_element(SCHOOLS)}, {start - 4}"),
            ("Skills", ", ".join(fake.random.sample(SKILLS, 4))),
        ],
    )
