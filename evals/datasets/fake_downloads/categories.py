"""Every fake category, and the formats it really shows up in."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import NotRequired, TypedDict

from faker import Faker

from evals.datasets.fake_downloads import admin, content, documents, money, photos, travel
from evals.datasets.fake_downloads.types import Expected


class Category(TypedDict):
    """One category. A TypedDict is a plain dict that mypy can still check."""

    formats: list[str]
    # Document categories make a Doc, and render.py draws it in the chosen format.
    content: NotRequired[Callable[[Faker, datetime], content.Doc]]
    # Everything else writes its own file, and returns what it put in it.
    writer: NotRequired[Callable[[Faker, Path, str, datetime], Expected]]


# Only realistic pairs: a boarding pass can be a PDF or a screenshot, never an mp3.
CATEGORIES: dict[str, Category] = {
    "receipt": {"formats": ["pdf", "png", "jpg", "eml"], "content": money.receipt},
    "invoice": {"formats": ["pdf", "eml"], "content": money.invoice},
    "utility_bill": {"formats": ["pdf", "png", "eml"], "content": money.utility_bill},
    "bank_statement": {"formats": ["pdf", "csv"], "content": money.bank_statement},
    "payslip": {"formats": ["pdf", "jpg"], "content": money.payslip},
    "boarding_pass": {"formats": ["pdf", "png", "eml"], "content": travel.boarding_pass},
    "hotel_booking": {"formats": ["pdf", "png", "eml"], "content": travel.hotel_booking},
    "car_rental": {"formats": ["pdf", "eml"], "content": travel.car_rental},
    "event_ticket": {"formats": ["pdf", "png"], "content": travel.event_ticket},
    "word_document": {"formats": ["docx", "pdf"], "content": documents.word_document},
    "spreadsheet": {"formats": ["xlsx", "csv"], "content": documents.spreadsheet},
    "slide_deck": {"formats": ["pptx", "pdf"], "content": documents.slide_deck},
    "resume": {"formats": ["docx", "pdf"], "content": documents.resume},
    "id_scan": {"formats": ["jpg", "pdf"], "content": admin.id_scan},
    "tax_form": {"formats": ["pdf", "jpg"], "content": admin.tax_form},
    "contract": {"formats": ["pdf", "docx"], "content": admin.contract},
    "calendar_invite": {"formats": ["ics", "eml"], "content": admin.calendar_invite},
    "contact_card": {"formats": ["vcf"], "content": admin.contact_card},
    "screenshot": {"formats": ["png"], "content": content.screenshot},
    "photo": {"formats": ["jpg"], "writer": photos.write_photo},
    # The last three have no content or writer: generate.py builds them from the others.
    "nested_folder": {"formats": ["folder"]},
    "archive": {"formats": ["zip", "tar.gz", "7z"]},
    "partial_download": {"formats": ["crdownload", "part"]},
}

# TODO: add the other 37 categories from the list, a few at a time
