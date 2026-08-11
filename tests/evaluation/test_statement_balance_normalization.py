from __future__ import annotations

from decimal import Decimal

from experiments.metadata.normalize_statement_balances import (
    normalize_statement_balance,
    validate_statement_balances,
)


def test_currency_balance_is_normalized() -> None:
    result = normalize_statement_balance(
        "$1,234.56"
    )

    assert result.decimal_value == Decimal("1234.56")
    assert result.normalized_value == "1234.56"
    assert result.currency == "USD"
    assert result.is_valid is True


def test_negative_balance_is_supported() -> None:
    result = normalize_statement_balance(
        "-45.20",
        expected_currency="USD",
    )

    assert result.decimal_value == Decimal("-45.20")
    assert result.currency == "USD"
    assert result.needs_review is False


def test_parentheses_mean_negative_balance() -> None:
    result = normalize_statement_balance(
        "($120.00)"
    )

    assert result.decimal_value == Decimal("-120.00")
    assert result.currency == "USD"


def test_debit_suffix_means_negative_balance() -> None:
    result = normalize_statement_balance(
        "75.00 DR",
        expected_currency="USD",
    )

    assert result.decimal_value == Decimal("-75.00")


def test_credit_suffix_remains_positive() -> None:
    result = normalize_statement_balance(
        "250.00 CR",
        expected_currency="USD",
    )

    assert result.decimal_value == Decimal("250.00")


def test_missing_currency_requires_review() -> None:
    result = normalize_statement_balance(
        "586.71"
    )

    assert result.is_valid is True
    assert result.needs_review is True
    assert result.warning == "balance_currency_missing"


def test_expected_currency_resolves_missing_symbol() -> None:
    result = normalize_statement_balance(
        "586.71",
        expected_currency="USD",
    )

    assert result.currency == "USD"
    assert result.needs_review is False


def test_currency_mismatch_requires_review() -> None:
    result = normalize_statement_balance(
    "£100.00",
    expected_currency="USD",
)

    assert result.currency == "GBP"
    assert result.needs_review is True
    assert result.warning == "balance_currency_mismatch"


def test_malformed_balance_is_rejected() -> None:
    result = normalize_statement_balance(
        "$1,2x4.56"
    )

    assert result.decimal_value is None
    assert result.is_valid is False
    assert result.warning == "balance_unrecognized"


def test_unmatched_parenthesis_is_rejected() -> None:
    result = normalize_statement_balance(
        "($120.00"
    )

    assert result.is_valid is False
    assert result.warning == "balance_unmatched_parenthesis"


def test_balance_change_is_calculated() -> None:
    result = validate_statement_balances(
        "69.96",
        "586.71",
        expected_currency="USD",
    )

    assert result.is_valid is True
    assert result.balance_change == Decimal("516.75")
    assert result.warnings == ()


def test_invalid_balance_marks_result_for_review() -> None:
    result = validate_statement_balances(
        "bad value",
        "586.71",
        expected_currency="USD",
    )

    assert result.is_valid is False
    assert result.needs_review is True
    assert "opening_balance_unrecognized" in result.warnings
