from __future__ import annotations

from decimal import Decimal

import pytest

from experiments.reconciliation.reconcile_statement_totals import (
    calculate_transaction_totals,
    reconcile_statement_totals,
)
from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
    TransactionSource,
)


def build_source(
    text: str = "10/02 Test transaction 10.00 90.00",
) -> TransactionSource:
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
        source_text=text,
        confidence=0.95,
    )


def build_debit(
    index: int,
    amount: str,
    balance: str | None = None,
) -> NormalizedTransaction:
    decimal_amount = Decimal(amount)

    return NormalizedTransaction(
        transaction_index=index,
        transaction_date="2025-10-02",
        description="Debit Transaction",
        transaction_type="debit",
        amount=decimal_amount,
        debit=decimal_amount,
        credit=None,
        balance=(
            Decimal(balance)
            if balance is not None
            else None
        ),
        currency="USD",
        source=build_source(),
        confidence=0.95,
        status="valid",
    )


def build_credit(
    index: int,
    amount: str,
    balance: str | None = None,
) -> NormalizedTransaction:
    decimal_amount = Decimal(amount)

    return NormalizedTransaction(
        transaction_index=index,
        transaction_date="2025-10-03",
        description="Credit Transaction",
        transaction_type="credit",
        amount=decimal_amount,
        debit=None,
        credit=decimal_amount,
        balance=(
            Decimal(balance)
            if balance is not None
            else None
        ),
        currency="USD",
        source=build_source(),
        confidence=0.96,
        status="valid",
    )


def build_unknown(
    index: int,
) -> NormalizedTransaction:
    return NormalizedTransaction(
        transaction_index=index,
        transaction_date=None,
        description="Unknown Transaction",
        transaction_type="unknown",
        amount=None,
        debit=None,
        credit=None,
        balance=None,
        currency="USD",
        source=build_source(),
        confidence=0.50,
        status="review_required",
        warnings=["transaction_amount_missing"],
    )


def test_calculate_transaction_totals() -> None:
    transactions = [
        build_debit(1, "25.50"),
        build_credit(2, "100.00"),
        build_debit(3, "4.50"),
    ]

    total_debits, total_credits, warnings = (
        calculate_transaction_totals(transactions)
    )

    assert total_debits == Decimal("30.00")
    assert total_credits == Decimal("100.00")
    assert warnings == []


def test_reconciled_statement_totals() -> None:
    transactions = [
        build_debit(1, "25.00", "75.00"),
        build_credit(2, "75.00", "150.00"),
    ]

    result = reconcile_statement_totals(
        transactions,
        opening_balance="100.00",
        closing_balance="150.00",
        currency="USD",
    )

    assert result.total_debits == Decimal("25.00")
    assert result.total_credits == Decimal("75.00")
    assert result.calculated_closing_balance == Decimal(
        "150.00"
    )
    assert result.balance_difference == Decimal("0.00")
    assert result.status == "reconciled"
    assert result.is_reconciled is True
    assert result.warnings == []


def test_closing_balance_mismatch_is_not_reconciled() -> None:
    transactions = [
        build_debit(1, "25.00"),
        build_credit(2, "75.00"),
    ]

    result = reconcile_statement_totals(
        transactions,
        opening_balance="100.00",
        closing_balance="140.00",
        currency="USD",
    )

    assert result.calculated_closing_balance == Decimal(
        "150.00"
    )
    assert result.balance_difference == Decimal("10.00")
    assert result.status == "not_reconciled"

    assert (
        "statement_closing_balance_mismatch"
        in result.warnings
    )


def test_missing_opening_balance_requires_review() -> None:
    result = reconcile_statement_totals(
        [build_debit(1, "10.00")],
        opening_balance=None,
        closing_balance="90.00",
        currency="USD",
    )

    assert result.calculated_closing_balance is None
    assert result.balance_difference is None
    assert result.status == "review_required"
    assert "opening_balance_missing" in result.warnings


def test_missing_closing_balance_requires_review() -> None:
    result = reconcile_statement_totals(
        [build_debit(1, "10.00")],
        opening_balance="100.00",
        closing_balance=None,
        currency="USD",
    )

    assert result.calculated_closing_balance == Decimal(
        "90.00"
    )
    assert result.balance_difference is None
    assert result.status == "review_required"
    assert "closing_balance_missing" in result.warnings


def test_unknown_transaction_amount_requires_review() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "10.00"),
            build_unknown(2),
        ],
        opening_balance="100.00",
        closing_balance="90.00",
        currency="USD",
    )

    assert result.status == "review_required"

    assert (
        "transaction_amount_missing_at_index_2"
        in result.warnings
    )


def test_currency_is_inferred_from_transactions() -> None:
    result = reconcile_statement_totals(
        [build_credit(1, "50.00", "150.00")],
        opening_balance="100.00",
        closing_balance="150.00",
        currency=None,
    )

    assert result.currency == "USD"
    assert result.status == "reconciled"


def test_negative_tolerance_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="tolerance cannot be negative",
    ):
        reconcile_statement_totals(
            [],
            opening_balance="0.00",
            closing_balance="0.00",
            tolerance=Decimal("-0.01"),
        )


def test_invalid_balance_value_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="opening_balance must be a valid decimal",
    ):
        reconcile_statement_totals(
            [],
            opening_balance="not-a-number",
            closing_balance="0.00",
        )


def test_result_serialization() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "75.00", "150.00"),
        ],
        opening_balance="100.00",
        closing_balance="150.00",
        currency="USD",
    )

    serialized = result.as_dict()

    assert serialized["opening_balance"] == "100.00"
    assert serialized["closing_balance"] == "150.00"
    assert serialized["calculated_closing_balance"] == "150.00"
    assert serialized["total_debits"] == "25.00"
    assert serialized["total_credits"] == "75.00"
    assert serialized["balance_difference"] == "0.00"
    assert serialized["status"] == "reconciled"

def test_missing_opening_with_consistent_running_balances_is_partially_reconciled(
) -> None:
    transactions = [
        build_debit(
            1,
            "10.00",
            "90.00",
        ),
        build_credit(
            2,
            "5.00",
            "95.00",
        ),
        build_debit(
            3,
            "15.00",
            "80.00",
        ),
    ]

    result = reconcile_statement_totals(
        transactions,
        opening_balance=None,
        closing_balance="80.00",
        currency="USD",
    )

    assert result.status == "review_required"

    assert result.checked_balance_count == 2
    assert result.matched_balance_count == 2
    assert result.mismatched_balance_count == 0

    assert result.is_reconciled is True
    assert result.verification_scope == "partial"

    assert (
        result.as_dict()["verification_scope"]
        == "partial"
    )

    assert "opening_balance_missing" in result.warnings

    assert (
        "previous_balance_unavailable_at_index_1"
        in result.warnings
    )


def test_missing_opening_without_usable_balance_checks_is_not_reconciled(
) -> None:
    result = reconcile_statement_totals(
        [
            build_debit(
                1,
                "10.00",
            )
        ],
        opening_balance=None,
        closing_balance="90.00",
        currency="USD",
    )

    assert result.status == "review_required"
    assert result.checked_balance_count == 0
    assert result.is_reconciled is False
    assert result.verification_scope == "none"


def test_missing_transaction_amount_does_not_become_partial_reconciliation(
) -> None:
    result = reconcile_statement_totals(
        [
            build_unknown(1),
            build_credit(
                2,
                "50.00",
                "150.00",
            ),
        ],
        opening_balance="100.00",
        closing_balance="150.00",
        currency="USD",
    )

    assert result.status == "review_required"

    assert result.checked_balance_count == 1
    assert result.matched_balance_count == 1
    assert result.mismatched_balance_count == 0

    assert result.is_reconciled is False

    assert (
        "transaction_amount_missing_at_index_1"
        in result.warnings
    )
