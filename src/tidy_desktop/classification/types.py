"""The labels every classifier picks from. The eval scores against the same list."""

from enum import StrEnum


class DocumentType(StrEnum):
    """What kind of file this is."""

    RECEIPT = "receipt"  # purchase receipt
    INVOICE = "invoice"  # billing invoice
    BILL = "bill"  # utility or service bill
    BANK_STATEMENT = "bank_statement"  # bank account statement
    PAYSLIP = "payslip"  # employee payslip
    TRAVEL_BOOKING = "travel_booking"  # boarding pass, hotel or car rental confirmation
    TICKET = "ticket"  # entry to an event: concert, match, museum
    ID_DOCUMENT = "id_document"  # identification document (passport, ID card)
    TAX_FORM = "tax_form"  # tax-related form
    CONTRACT = "contract"  # legal contract
    DOCUMENT = "document"  # generic document
    SCREENSHOT = "screenshot"  # screenshot image
    PHOTO = "photo"  # photograph
    OTHER = "other"
