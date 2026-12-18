"""The manifest: the right answer for every generated file."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tidy_desktop.classification.types import DocumentType


class DatasetName(StrEnum):
    """Where a file in the fake Downloads folder comes from."""

    FAKE_DOWNLOADS = "fake_downloads"  # drawn by this generator, with exact text and EXIF
    CORD = "cord"  # real receipt photos with their text
    RVL_CDIP = "rvl_cdip"  # real scanned documents with their type
    SCREEN2WORDS = "screen2words"  # phone screenshots with written summaries
    COCO = "coco"  # everyday photos with written captions


class ExpectedLocation(BaseModel):
    """Where a fake photo says it was taken, in decimal degrees. South and west are negative."""

    model_config = ConfigDict(frozen=True)

    latitude: float
    longitude: float


class ExpectedPhoto(BaseModel):
    """The EXIF tags written into a fake photo."""

    model_config = ConfigDict(frozen=True)

    camera_make: str
    camera_model: str
    taken_at: datetime  # local time on the camera, with no time zone
    location: ExpectedLocation


# The fields Chapter 2 extracts, for 3 types. Only what the fake document really prints, so
# every answer can be checked against its text. Money is a Decimal made from the printed
# string, e.g. Decimal(f"{total:.2f}"), so a float rounding gap never fails a comparison.
# "type" tells the three apart when the manifest is read back from JSON.


class ExpectedReceipt(BaseModel):
    """A shop receipt's key details."""

    model_config = ConfigDict(frozen=True)

    type: Literal["receipt"] = "receipt"
    merchant: str  # the store's name, as printed at the top
    total: Decimal  # the "Total" line: subtotal plus tax
    currency: str  # ISO 4217 code; "USD" for every fake receipt, which prints "$"
    purchased_at: datetime  # local time in the footer, with no time zone


class ExpectedInvoice(BaseModel):
    """An invoice's or a utility bill's key details. Both ask for money by a due date."""

    model_config = ConfigDict(frozen=True)

    type: Literal["invoice"] = "invoice"
    issuer: str  # who asks for the money: the seller, or the utility provider
    number: str  # the invoice number, or the bill's account number
    total: Decimal  # "Total due" on an invoice, "Amount due" on a bill
    currency: str  # ISO 4217 code, e.g. "USD"
    issued: date | None = None  # printed on invoices; a bill shows a billing period instead
    due: date


class TravelKind(StrEnum):
    """Which of the three travel bookings this is."""

    FLIGHT = "flight"  # a boarding pass
    HOTEL = "hotel"
    CAR = "car"  # a car rental


class ExpectedTravel(BaseModel):
    """A boarding pass's, hotel booking's or car rental's key details."""

    model_config = ConfigDict(frozen=True)

    type: Literal["travel"] = "travel"
    kind: TravelKind
    provider: str  # the airline, hotel or rental company
    reference: str  # booking ref, confirmation or reservation number
    starts_at: datetime  # boarding, check-in or pick-up, local time
    ends_at: datetime | None = None  # check-out or drop-off; a boarding pass prints none
    total: Decimal | None = None  # the price; a boarding pass prints none
    currency: str | None = None  # set whenever total is


ExpectedFields = ExpectedReceipt | ExpectedInvoice | ExpectedTravel


class Expected(BaseModel):
    """What an extractor should find in a file. Only the parts that apply are set."""

    model_config = ConfigDict(frozen=True)

    text: str | None = None  # the visible text of a PDF, screenshot or paper photo
    photo: ExpectedPhoto | None = None  # the EXIF tags of a camera photo
    captions: tuple[str, ...] = ()  # human-written descriptions, from a public dataset
    fields: ExpectedFields | None = Field(default=None, discriminator="type")  # 3 types only


class ManifestEntry(BaseModel):
    """The right answer for one generated file or folder."""

    model_config = ConfigDict(frozen=True)

    path: str  # relative to the output folder; folders end with "/"
    doc_type: DocumentType | None = None  # set from doc_types.doc_type_for(category)
    category: str
    format: str
    dataset: DatasetName = DatasetName.FAKE_DOWNLOADS
    duplicate_of: str | None = None  # path of the original, when this is a copy
    scan_of: str | None = None  # path of the text PDF, when this is its image-only scan
    expected: Expected | None = None  # None when there is nothing to extract, e.g. an archive
