from __future__ import annotations

from decimal import Decimal

from experiments.transactions.normalize_transaction_balances import (
    normalize_transaction_balance,
)


def test_plain_balance_is_normalized() -> None:
    result = normalize_transaction_balance(
        "527.46"
    )

    assert result.balance == Decimal("527.46")
    assert result.is_valid is True
    assert result.needs_review is False


def test_currency_and_commas_are_supported() -> None:
    result = normalize_transaction_balance(
        "$1,527.46"
    )

    assert result.balance == Decimal("1527.46")
    assert result.is_valid is True


def test_negative_balance_is_supported() -> None:
    result = normalize_transaction_balance(
        "-42.50"
    )

    assert result.balance == Decimal("-42.50")


def test_parenthesized_balance_is_negative() -> None:
    result = normalize_transaction_balance(
        "($120.00)"
    )

    assert result.balance == Decimal("-120.00")


def test_dr_suffix_is_negative() -> None:
    result = normalize_transaction_balance(
        "75.00 DR"
    )

    assert result.balance == Decimal("-75.00")


def test_cr_suffix_is_positive() -> None:
    result = normalize_transaction_balance(
        "250.00 CR"
    )

    assert result.balance == Decimal("250.00")


def test_missing_none_balance_is_invalid() -> None:
    result = normalize_transaction_balance(
        None
    )

    assert result.balance is None
    assert result.is_valid is False
    assert result.needs_review is True

    assert (
        result.warning
        == "transaction_balance_missing"
    )


def test_empty_balance_is_invalid() -> None:
    result = normalize_transaction_balance(
        "   "
    )

    assert result.balance is None
    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_balance_missing"
    )


def test_malformed_balance_is_invalid() -> None:
    result = normalize_transaction_balance(
        "$1,2x7.46"
    )

    assert result.balance is None
    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_balance_unrecognized"
    )


def test_unmatched_parenthesis_is_invalid() -> None:
    result = normalize_transaction_balance(
        "($120.00"
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_balance_unmatched_parenthesis"
    )


def test_multiple_negative_markers_are_invalid() -> None:
    result = normalize_transaction_balance(
        "-75.00 DR"
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_balance_multiple_negative_markers"
    )


def test_conflicting_credit_and_negative_sign_is_invalid() -> None:
    result = normalize_transaction_balance(
        "-75.00 CR"
    )

    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_balance_conflicting_signs"
    )


def test_as_dict_serializes_decimal_balance() -> None:
    result = normalize_transaction_balance(
        "527.46"
    ).as_dict()

    assert result["raw_value"] == "527.46"
    assert result["balance"] == "527.46"
    assert result["is_valid"] is True
    assert result["needs_review"] is False
    assert result["warning"] is None
