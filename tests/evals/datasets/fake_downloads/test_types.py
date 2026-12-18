"""The field models survive a trip through the manifest's JSON as the right type."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from evals.datasets.fake_downloads.types import (
    Expected,
    ExpectedFields,
    ExpectedInvoice,
    ExpectedReceipt,
    ExpectedTravel,
    TravelKind,
)

RECEIPT = ExpectedReceipt(
    merchant="Acme Market",
    total=Decimal("15.44"),
    currency="USD",
    purchased_at=datetime(2026, 12, 4, 9, 30),
)
BILL = ExpectedInvoice(
    issuer="City Power", number="TEST-1234-5678", total=Decimal("88.10"), currency="USD",
    due=date(2026, 12, 25),
)  # fmt: skip
FLIGHT = ExpectedTravel(
    kind=TravelKind.FLIGHT, provider="Skyway", reference="ABC123",
    starts_at=datetime(2026, 12, 20, 7, 5),
)  # fmt: skip


@pytest.mark.parametrize("fields", [RECEIPT, BILL, FLIGHT])
def test_fields_round_trip_through_json(fields: ExpectedFields) -> None:
    expected = Expected(text="...", fields=fields)
    loaded = Expected.model_validate_json(expected.model_dump_json())
    assert loaded == expected
    assert type(loaded.fields) is type(fields)


def test_money_stays_exact() -> None:
    loaded = Expected.model_validate_json(Expected(fields=RECEIPT).model_dump_json())
    assert isinstance(loaded.fields, ExpectedReceipt)
    assert loaded.fields.total == Decimal("15.44")
