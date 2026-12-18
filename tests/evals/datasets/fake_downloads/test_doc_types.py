"""Every category has a right answer, so nothing counts as "other" by accident."""

import pytest

from evals.datasets.fake_downloads.doc_types import (
    DATASET_CATEGORY_TYPES,
    PUBLIC_CATEGORY_TYPES,
    doc_type_for,
    unmapped_categories,
)
from evals.datasets.public.download import RVL_CDIP_LABELS
from tidy_desktop.classification.types import DocumentType


def test_every_generator_category_has_a_type() -> None:
    assert unmapped_categories() == []


def test_every_public_category_has_a_type() -> None:
    """CORD, Screen2Words, COCO and all 16 RVL_CDIP_LABELS map to a type."""
    public = {"receipt", "screenshot", "photo", *RVL_CDIP_LABELS}
    assert public - set(PUBLIC_CATEGORY_TYPES) == set()


def test_shared_category_names_agree() -> None:
    """A name used by both maps, like "invoice", gives the same type in each."""
    shared = set(DATASET_CATEGORY_TYPES) & set(PUBLIC_CATEGORY_TYPES)
    for name in shared:
        assert DATASET_CATEGORY_TYPES[name] == PUBLIC_CATEGORY_TYPES[name], name


def test_doc_type_for_finds_generator_and_public_categories() -> None:
    assert doc_type_for("hotel_booking") == DocumentType.TRAVEL_BOOKING
    assert doc_type_for("memo") == DocumentType.DOCUMENT  # RVL-CDIP only


def test_doc_type_for_unknown_category_raises() -> None:
    with pytest.raises(KeyError, match="mystery"):
        doc_type_for("mystery")
