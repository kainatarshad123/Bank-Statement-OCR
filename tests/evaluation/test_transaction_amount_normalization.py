from __future__ import annotations

from decimal import Decimal

from experiments.transactions.normalize_transaction_amounts import (
    normalize_debit_credit_columns,
    normalize_signed_transaction_amount,
)


def test_negative_signed_amount_becomes_debit() -> None:
    result = normalize_signed_transaction_amount(
        "-42.50"
    )

    assert result.amount == Decimal("42.50")
    assert result.debit == Decimal("42.50")
    assert result.credit is None
    assert result.transaction_type == "debit"
    assert result.is_valid is True
    assert result.needs_review is False


def test_parenthesized_amount_becomes_debit() -> None:
    result = normalize_signed_transaction_amount(
        "($120.00)"
    )

    assert result.amount == Decimal("120.00")
    assert result.debit == Decimal("120.00")
    assert result.transaction_type == "debit"


def test_dr_suffix_becomes_debit() -> None:
    result = normalize_signed_transaction_amount(
        "75.00 DR"
    )

    assert result.debit == Decimal("75.00")
    assert result.credit is None
    assert result.transaction_type == "debit"


def test_positive_sign_becomes_credit() -> None:
    result = normalize_signed_transaction_amount(
        "+250.00"
    )

    assert result.amount == Decimal("250.00")
    assert result.credit == Decimal("250.00")
    assert result.debit is None
    assert result.transaction_type == "credit"
    assert result.needs_review is False


def test_cr_suffix_becomes_credit() -> None:
    result = normalize_signed_transaction_amount(
        "$1,200.00 CR"
    )

    assert result.amount == Decimal("1200.00")
    assert result.credit == Decimal("1200.00")
    assert result.transaction_type == "credit"


def test_unsigned_positive_requires_review() -> None:
    result = normalize_signed_transaction_amount(
        "42.50"
    )

    assert result.amount == Decimal("42.50")
    assert result.credit == Decimal("42.50")
    assert result.transaction_type == "credit"
    assert result.is_valid is True
    assert result.needs_review is True

    assert (
        result.warning
        == "transaction_amount_unsigned_positive"
    )


def test_malformed_signed_amount_is_invalid() -> None:
    result = normalize_signed_transaction_amount(
        "$1,2x4.56"
    )

    assert result.amount is None
    assert result.debit is None
    assert result.credit is None
    assert result.transaction_type == "unknown"
    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_amount_unrecognized"
    )


def test_unmatched_parenthesis_is_invalid() -> None:
    result = normalize_signed_transaction_amount(
        "($120.00"
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_amount_unmatched_parenthesis"
    )


def test_multiple_negative_markers_are_invalid() -> None:
    result = normalize_signed_transaction_amount(
        "-75.00 DR"
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_amount_multiple_negative_markers"
    )


def test_conflicting_credit_and_negative_sign_is_invalid() -> None:
    result = normalize_signed_transaction_amount(
        "-75.00 CR"
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_amount_conflicting_signs"
    )


def test_separate_debit_column_is_normalized() -> None:
    result = normalize_debit_credit_columns(
        "42.50",
        None,
    )

    assert result.amount == Decimal("42.50")
    assert result.debit == Decimal("42.50")
    assert result.credit is None
    assert result.transaction_type == "debit"
    assert result.needs_review is False


def test_separate_credit_column_is_normalized() -> None:
    result = normalize_debit_credit_columns(
        None,
        "$1,200.00",
    )

    assert result.amount == Decimal("1200.00")
    assert result.credit == Decimal("1200.00")
    assert result.debit is None
    assert result.transaction_type == "credit"


def test_both_columns_present_is_invalid() -> None:
    result = normalize_debit_credit_columns(
        "42.50",
        "100.00",
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_has_both_debit_and_credit"
    )


def test_both_columns_empty_is_invalid() -> None:
    result = normalize_debit_credit_columns(
        None,
        None,
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_amount_missing"
    )


def test_negative_value_in_debit_column_is_still_debit() -> None:
    result = normalize_debit_credit_columns(
        "-42.50",
        None,
    )

    assert result.debit == Decimal("42.50")
    assert result.transaction_type == "debit"


def test_negative_value_in_credit_column_is_normalized_to_credit() -> None:
    result = normalize_debit_credit_columns(
        None,
        "-100.00",
    )

    assert result.credit == Decimal("100.00")
    assert result.transaction_type == "credit"


def test_as_dict_serializes_decimal_values() -> None:
    result = normalize_debit_credit_columns(
        "42.50",
        None,
    ).as_dict()

    assert result["amount"] == "42.50"
    assert result["debit"] == "42.50"
    assert result["credit"] is None
    assert result["transaction_type"] == "debit"
