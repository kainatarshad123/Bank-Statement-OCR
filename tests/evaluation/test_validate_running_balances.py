from __future__ import annotations

from decimal import Decimal

import pytest

from experiments.reconciliation.validate_running_balances import (
    count_balance_check_statuses,
    validate_running_balances,
)
from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
    TransactionSource,
)


def build_source() -> TransactionSource:
    return TransactionSource(
        page_number=1,
        bounding_box={
            "x0": 10.0,
            "y0": 20.0,
            "x1": 300.0,
            "y1": 40.0,
            "page_width": 612.0,
            "page_height": 792.0,
            "coordinate_origin": "top_left",
        },
        extraction_method="ocr",
        source_text="Transaction source row",
        confidence=0.95,
    )


def build_debit(index: int, amount: str, balance: str | None) -> NormalizedTransaction:
    debit = Decimal(amount)
    return NormalizedTransaction(
        transaction_index=index,
        transaction_date="2025-10-02",
        description="Debit Transaction",
        transaction_type="debit",
        amount=debit,
        debit=debit,
        credit=None,
        balance=Decimal(balance) if balance is not None else None,
        currency="USD",
        source=build_source(),
        confidence=0.95,
        status="valid",
    )


def build_credit(index: int, amount: str, balance: str | None) -> NormalizedTransaction:
    credit = Decimal(amount)
    return NormalizedTransaction(
        transaction_index=index,
        transaction_date="2025-10-03",
        description="Credit Transaction",
        transaction_type="credit",
        amount=credit,
        debit=None,
        credit=credit,
        balance=Decimal(balance) if balance is not None else None,
        currency="USD",
        source=build_source(),
        confidence=0.95,
        status="valid",
    )


def build_unknown(index: int, balance: str | None) -> NormalizedTransaction:
    return NormalizedTransaction(
        transaction_index=index,
        transaction_date=None,
        description="Unknown Transaction",
        transaction_type="unknown",
        amount=None,
        debit=None,
        credit=None,
        balance=Decimal(balance) if balance is not None else None,
        currency="USD",
        source=build_source(),
        confidence=0.50,
        status="review_required",
    )


def test_single_debit_balance_matches() -> None:
    check = validate_running_balances(
        [build_debit(1, "25.00", "75.00")],
        opening_balance="100.00",
    )[0]
    assert check.expected_balance == Decimal("75.00")
    assert check.reported_balance == Decimal("75.00")
    assert check.difference == Decimal("0.00")
    assert check.status == "matched"
    assert check.warning is None


def test_single_credit_balance_matches() -> None:
    check = validate_running_balances(
        [build_credit(1, "50.00", "150.00")],
        opening_balance="100.00",
    )[0]
    assert check.expected_balance == Decimal("150.00")
    assert check.status == "matched"


def test_multiple_running_balances_match() -> None:
    checks = validate_running_balances(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "50.00", "125.00"),
            build_debit(3, "10.00", "115.00"),
        ],
        opening_balance="100.00",
    )
    assert [check.status for check in checks] == [
        "matched",
        "matched",
        "matched",
    ]


def test_running_balance_mismatch_is_detected() -> None:
    check = validate_running_balances(
        [build_debit(1, "25.00", "70.00")],
        opening_balance="100.00",
    )[0]
    assert check.expected_balance == Decimal("75.00")
    assert check.reported_balance == Decimal("70.00")
    assert check.difference == Decimal("5.00")
    assert check.status == "mismatched"
    assert check.warning == "running_balance_mismatch_at_index_1"


def test_missing_opening_balance_skips_first_check() -> None:
    check = validate_running_balances(
        [build_debit(1, "25.00", "75.00")],
        opening_balance=None,
    )[0]
    assert check.status == "not_checked"
    assert check.expected_balance is None
    assert check.warning == "previous_balance_unavailable_at_index_1"


def test_missing_first_opening_uses_reported_balance_next() -> None:
    checks = validate_running_balances(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "50.00", "125.00"),
        ],
        opening_balance=None,
    )
    assert checks[0].status == "not_checked"
    assert checks[1].status == "matched"


def test_missing_reported_balance_is_not_checked() -> None:
    check = validate_running_balances(
        [build_debit(1, "25.00", None)],
        opening_balance="100.00",
    )[0]
    assert check.expected_balance == Decimal("75.00")
    assert check.reported_balance is None
    assert check.status == "not_checked"
    assert check.warning == "reported_balance_missing_at_index_1"


def test_unknown_amount_is_not_checked() -> None:
    check = validate_running_balances(
        [build_unknown(1, "100.00")],
        opening_balance="100.00",
    )[0]
    assert check.status == "not_checked"
    assert check.warning == "transaction_amount_missing_at_index_1"


def test_count_balance_check_statuses() -> None:
    checks = validate_running_balances(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "50.00", "120.00"),
            build_unknown(3, "120.00"),
        ],
        opening_balance="100.00",
    )
    assert count_balance_check_statuses(checks) == (2, 1, 1)


def test_negative_tolerance_is_rejected() -> None:
    with pytest.raises(ValueError, match="tolerance cannot be negative"):
        validate_running_balances(
            [],
            opening_balance="100.00",
            tolerance=Decimal("-0.01"),
        )
