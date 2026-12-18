"""The right DocumentType for every generator category and public dataset label."""

from evals.datasets.fake_downloads.categories import CATEGORIES
from tidy_desktop.classification.types import DocumentType

# The right type for every generator category in CATEGORIES.
DATASET_CATEGORY_TYPES: dict[str, DocumentType] = {
    # Money
    "receipt": DocumentType.RECEIPT,
    "invoice": DocumentType.INVOICE,
    "utility_bill": DocumentType.BILL,
    "bank_statement": DocumentType.BANK_STATEMENT,
    "payslip": DocumentType.PAYSLIP,
    # Travel: the three booking kinds share one type, since they share one field schema
    "boarding_pass": DocumentType.TRAVEL_BOOKING,
    "hotel_booking": DocumentType.TRAVEL_BOOKING,
    "car_rental": DocumentType.TRAVEL_BOOKING,
    "event_ticket": DocumentType.TICKET,
    # Office files: "document" means a general file with no fields worth pulling out
    "word_document": DocumentType.DOCUMENT,
    "spreadsheet": DocumentType.DOCUMENT,
    "slide_deck": DocumentType.DOCUMENT,
    "resume": DocumentType.DOCUMENT,
    # Admin
    "id_scan": DocumentType.ID_DOCUMENT,
    "tax_form": DocumentType.TAX_FORM,
    "contract": DocumentType.CONTRACT,
    # .ics and .vcf are data files, not documents, and the format alone already names them
    "calendar_invite": DocumentType.OTHER,
    "contact_card": DocumentType.OTHER,
    "screenshot": DocumentType.SCREENSHOT,
    "photo": DocumentType.PHOTO,
    # Clutter: nothing to read inside. A folder is never classified (load_samples skips it),
    # but it needs an answer so the manifest is complete.
    "nested_folder": DocumentType.OTHER,
    "archive": DocumentType.OTHER,
    "partial_download": DocumentType.OTHER,
}

# The right type for every public sample's category, set in evals/datasets/public/download.py.
# Some names repeat a generator category ("receipt", "invoice", "resume"); they agree.
PUBLIC_CATEGORY_TYPES: dict[str, DocumentType] = {
    "receipt": DocumentType.RECEIPT,  # CORD
    "screenshot": DocumentType.SCREENSHOT,  # Screen2Words
    "photo": DocumentType.PHOTO,  # COCO
    # RVL-CDIP: old office scans. Only "invoice" matches one of our types with fields;
    # the rest are general paperwork, which is what "document" means.
    "invoice": DocumentType.INVOICE,
    "letter": DocumentType.DOCUMENT,
    "form": DocumentType.DOCUMENT,  # generic forms; none are tax forms
    "email": DocumentType.DOCUMENT,  # a printed and scanned email, not an .eml file
    "handwritten": DocumentType.DOCUMENT,
    "advertisement": DocumentType.DOCUMENT,
    "scientific_report": DocumentType.DOCUMENT,
    "scientific_publication": DocumentType.DOCUMENT,
    "specification": DocumentType.DOCUMENT,
    "news_article": DocumentType.DOCUMENT,
    "budget": DocumentType.DOCUMENT,  # a planning sheet, not a bill or statement
    "presentation": DocumentType.DOCUMENT,
    "questionnaire": DocumentType.DOCUMENT,
    "resume": DocumentType.DOCUMENT,
    "memo": DocumentType.DOCUMENT,
    "file_folder": DocumentType.OTHER,  # a scan of a folder's cover: almost no content
}


def doc_type_for(category: str) -> DocumentType:
    """The type for a generator or public category.

    Raises KeyError naming the category when it has no mapping, so a new category can't
    silently count as "other".
    """
    if category in DATASET_CATEGORY_TYPES:
        return DATASET_CATEGORY_TYPES[category]
    if category in PUBLIC_CATEGORY_TYPES:
        return PUBLIC_CATEGORY_TYPES[category]
    raise KeyError(f"no DocumentType for category {category!r}: add it to doc_types.py")


def unmapped_categories() -> list[str]:
    """Generator categories missing from DATASET_CATEGORY_TYPES. Empty when all are mapped."""
    return sorted(set(CATEGORIES) - set(DATASET_CATEGORY_TYPES))
