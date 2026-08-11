from __future__ import annotations

from decimal import Decimal

import pytest

from experiments.reconciliation.reconciliation_schema import (
    StatementReconciliation,
    TransactionBalanceCheck,
)


def test_transaction_balance_check_serialization() -> None:
    check = TransactionBalanceCheck(
        transaction_index=1,
        expected_balance=Decimal("65.73"),
        reported_balance=Decimal("65.73"),
        difference=Decimal("0.00"),
        status="matched",
    )

    assert check.as_dict() == {
        "transaction_index": 1,
        "expected_balance": "65.73",
        "reported_balance": "65.73",
        "difference": "0.00",
        "status": "matched",
        "warning": None,
    }


def test_transaction_balance_check_requires_valid_index() -> None:
    with pytest.raises(
        ValueError,
        match="transaction_index must be at least 1",
    ):
        TransactionBalanceCheck(
            transaction_index=0,
            expected_balance=None,
            reported_balance=None,
            difference=None,
            status="not_checked",
        )


def test_mismatched_check_requires_warning() -> None:
    with pytest.raises(
        ValueError,
        match="must include a warning",
    ):
        TransactionBalanceCheck(
            transaction_index=1,
            expected_balance=Decimal("100.00"),
            reported_balance=Decimal("90.00"),
            difference=Decimal("-10.00"),
            status="mismatched",
        )


def test_reconciled_statement_properties() -> None:
    result = StatementReconciliation(
        opening_balance=Decimal("69.96"),
        closing_balance=Decimal("586.71"),
        calculated_closing_balance=Decimal("586.71"),
        total_debits=Decimal("1359.27"),
        total_credits=Decimal("1876.02"),
        balance_difference=Decimal("0.00"),
        transaction_count=33,
        checked_balance_count=33,
        matched_balance_count=33,
        mismatched_balance_count=0,
        status="reconciled",
        currency="USD",
    )

    assert result.is_reconciled is True
    assert result.has_balance_mismatches is False


def test_reconciliation_serializes_decimal_values() -> None:
    result = StatementReconciliation(
        opening_balance=Decimal("69.96"),
        closing_balance=Decimal("586.71"),
        calculated_closing_balance=Decimal("586.71"),
        total_debits=Decimal("1359.27"),
        total_credits=Decimal("1876.02"),
        balance_difference=Decimal("0.00"),
        transaction_count=33,
        checked_balance_count=33,
        matched_balance_count=33,
        mismatched_balance_count=0,
        status="reconciled",
        currency="USD",
    )

    serialized = result.as_dict()

    assert serialized["opening_balance"] == "69.96"
    assert serialized["closing_balance"] == "586.71"
    assert serialized["calculated_closing_balance"] == "586.71"
    assert serialized["total_debits"] == "1359.27"
    assert serialized["total_credits"] == "1876.02"
    assert serialized["balance_difference"] == "0.00"


def test_reconciliation_serializes_balance_checks() -> None:
    check = TransactionBalanceCheck(
        transaction_index=1,
        expected_balance=Decimal("65.73"),
        reported_balance=Decimal("65.73"),
        difference=Decimal("0.00"),
        status="matched",
    )

    result = StatementReconciliation(
        opening_balance=Decimal("69.96"),
        closing_balance=Decimal("65.73"),
        calculated_closing_balance=Decimal("65.73"),
        total_debits=Decimal("4.23"),
        total_credits=Decimal("0.00"),
        balance_difference=Decimal("0.00"),
        transaction_count=1,
        checked_balance_count=1,
        matched_balance_count=1,
        mismatched_balance_count=0,
        status="reconciled",
        currency="USD",
        balance_checks=[check],
    )

    assert result.as_dict()["balance_checks"] == [
        check.as_dict()
    ]


def test_negative_transaction_count_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="transaction_count cannot be negative",
    ):
        StatementReconciliation(
            opening_balance=None,
            closing_balance=None,
            calculated_closing_balance=None,
            total_debits=Decimal("0.00"),
            total_credits=Decimal("0.00"),
            balance_difference=None,
            transaction_count=-1,
            checked_balance_count=0,
            matched_balance_count=0,
            mismatched_balance_count=0,
            status="review_required",
        )


def test_checked_count_cannot_exceed_transaction_count() -> None:
    with pytest.raises(
        ValueError,
        match="cannot exceed transaction_count",
    ):
        StatementReconciliation(
            opening_balance=None,
            closing_balance=None,
            calculated_closing_balance=None,
            total_debits=Decimal("0.00"),
            total_credits=Decimal("0.00"),
            balance_difference=None,
            transaction_count=1,
            checked_balance_count=2,
            matched_balance_count=0,
            mismatched_balance_count=0,
            status="review_required",
        )


def test_matched_and_mismatched_counts_are_validated() -> None:
    with pytest.raises(
        ValueError,
        match="cannot exceed checked_balance_count",
    ):
        StatementReconciliation(
            opening_balance=None,
            closing_balance=None,
            calculated_closing_balance=None,
            total_debits=Decimal("0.00"),
            total_credits=Decimal("0.00"),
            balance_difference=None,
            transaction_count=3,
            checked_balance_count=2,
            matched_balance_count=2,
            mismatched_balance_count=1,
            status="review_required",
        )


def test_not_reconciled_requires_warning() -> None:
    with pytest.raises(
        ValueError,
        match="must include a warning",
    ):
        StatementReconciliation(
            opening_balance=Decimal("100.00"),
            closing_balance=Decimal("90.00"),
            calculated_closing_balance=Decimal("80.00"),
            total_debits=Decimal("20.00"),
            total_credits=Decimal("0.00"),
            balance_difference=Decimal("-10.00"),
            transaction_count=1,
            checked_balance_count=1,
            matched_balance_count=0,
            mismatched_balance_count=1,
            status="not_reconciled",
        )
