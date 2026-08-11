from __future__ import annotations

from decimal import Decimal

from experiments.reconciliation.reconcile_statement_totals import (
    reconcile_statement_totals,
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


def build_debit(
    index: int,
    amount: str,
    balance: str | None,
) -> NormalizedTransaction:
    value = Decimal(amount)

    return NormalizedTransaction(
        transaction_index=index,
        transaction_date="2025-10-02",
        description="Debit Transaction",
        transaction_type="debit",
        amount=value,
        debit=value,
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
    balance: str | None,
) -> NormalizedTransaction:
    value = Decimal(amount)

    return NormalizedTransaction(
        transaction_index=index,
        transaction_date="2025-10-03",
        description="Credit Transaction",
        transaction_type="credit",
        amount=value,
        debit=None,
        credit=value,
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


def build_unknown(
    index: int,
    balance: str | None,
) -> NormalizedTransaction:
    return NormalizedTransaction(
        transaction_index=index,
        transaction_date=None,
        description="Unknown Transaction",
        transaction_type="unknown",
        amount=None,
        debit=None,
        credit=None,
        balance=(
            Decimal(balance)
            if balance is not None
            else None
        ),
        currency="USD",
        source=build_source(),
        confidence=0.50,
        status="review_required",
    )


def test_reconciled_result_includes_balance_checks() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "50.00", "125.00"),
        ],
        opening_balance="100.00",
        closing_balance="125.00",
        currency="USD",
    )

    assert len(result.balance_checks) == 2
    assert result.checked_balance_count == 2
    assert result.matched_balance_count == 2
    assert result.mismatched_balance_count == 0
    assert result.status == "reconciled"


def test_running_balance_mismatch_changes_final_status() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "25.00", "70.00"),
            build_credit(2, "50.00", "120.00"),
        ],
        opening_balance="100.00",
        closing_balance="125.00",
        currency="USD",
    )

    assert result.balance_difference == Decimal("0.00")
    assert result.mismatched_balance_count == 1
    assert result.status == "not_reconciled"

    assert (
        "running_balance_mismatch_at_index_1"
        in result.warnings
    )


def test_statement_mismatch_stays_not_reconciled() -> None:
    result = reconcile_statement_totals(
        [build_debit(1, "25.00", "75.00")],
        opening_balance="100.00",
        closing_balance="70.00",
        currency="USD",
    )

    assert result.matched_balance_count == 1
    assert result.status == "not_reconciled"

    assert (
        "statement_closing_balance_mismatch"
        in result.warnings
    )


def test_missing_opening_balance_requires_review() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "50.00", "125.00"),
        ],
        opening_balance=None,
        closing_balance="125.00",
        currency="USD",
    )

    assert result.checked_balance_count == 1
    assert result.matched_balance_count == 1
    assert result.status == "review_required"

    assert "opening_balance_missing" in result.warnings
    assert (
        "previous_balance_unavailable_at_index_1"
        in result.warnings
    )


def test_missing_reported_balance_requires_review() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "25.00", None),
            build_credit(2, "50.00", "125.00"),
        ],
        opening_balance="100.00",
        closing_balance="125.00",
        currency="USD",
    )

    assert result.checked_balance_count == 1
    assert result.matched_balance_count == 1
    assert result.status == "review_required"

    assert (
        "reported_balance_missing_at_index_1"
        in result.warnings
    )


def test_unknown_amount_requires_review() -> None:
    result = reconcile_statement_totals(
        [
            build_unknown(1, "100.00"),
            build_credit(2, "50.00", "150.00"),
        ],
        opening_balance="100.00",
        closing_balance="150.00",
        currency="USD",
    )

    assert result.checked_balance_count == 1
    assert result.matched_balance_count == 1
    assert result.status == "review_required"

    assert (
        "transaction_amount_missing_at_index_1"
        in result.warnings
    )


def test_balance_check_counts_are_serialized() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "25.00", "75.00"),
            build_credit(2, "50.00", "125.00"),
        ],
        opening_balance="100.00",
        closing_balance="125.00",
        currency="USD",
    )

    serialized = result.as_dict()

    assert serialized["checked_balance_count"] == 2
    assert serialized["matched_balance_count"] == 2
    assert serialized["mismatched_balance_count"] == 0
    assert len(serialized["balance_checks"]) == 2


def test_balance_check_warning_is_not_duplicated() -> None:
    result = reconcile_statement_totals(
        [build_unknown(1, "100.00")],
        opening_balance="100.00",
        closing_balance="100.00",
        currency="USD",
    )

    warning = "transaction_amount_missing_at_index_1"

    assert result.warnings.count(warning) == 1


def test_empty_statement_can_reconcile() -> None:
    result = reconcile_statement_totals(
        [],
        opening_balance="100.00",
        closing_balance="100.00",
        currency="USD",
    )

    assert result.transaction_count == 0
    assert result.checked_balance_count == 0
    assert result.balance_checks == []
    assert result.status == "reconciled"


def test_multiple_mismatches_are_counted() -> None:
    result = reconcile_statement_totals(
        [
            build_debit(1, "10.00", "80.00"),
            build_credit(2, "20.00", "95.00"),
            build_debit(3, "5.00", "90.00"),
        ],
        opening_balance="100.00",
        closing_balance="105.00",
        currency="USD",
    )

    assert result.checked_balance_count == 3
    assert result.matched_balance_count == 1
    assert result.mismatched_balance_count == 2
    assert result.status == "not_reconciled"
