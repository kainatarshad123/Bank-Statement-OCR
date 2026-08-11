from __future__ import annotations

from experiments.transactions.normalize_transaction_descriptions import (
    join_transaction_description_lines,
    normalize_reference_label,
    normalize_transaction_description,
)


def test_plain_description_is_preserved() -> None:
    result = normalize_transaction_description(
        "Grocery Store"
    )

    assert result.normalized_value == "Grocery Store"
    assert result.is_valid is True
    assert result.needs_review is False


def test_repeated_spaces_are_removed() -> None:
    result = normalize_transaction_description(
        "Grocery     Store"
    )

    assert result.normalized_value == "Grocery Store"


def test_leading_numeric_date_is_removed() -> None:
    result = normalize_transaction_description(
        "10/12 Grocery Store"
    )

    assert result.normalized_value == "Grocery Store"


def test_leading_date_with_year_is_removed() -> None:
    result = normalize_transaction_description(
        "10/12/2025 Grocery Store"
    )

    assert result.normalized_value == "Grocery Store"


def test_leading_iso_date_is_removed() -> None:
    result = normalize_transaction_description(
        "2025-10-12 Grocery Store"
    )

    assert result.normalized_value == "Grocery Store"


def test_leading_month_name_date_is_removed() -> None:
    result = normalize_transaction_description(
        "October 12 Grocery Store"
    )

    assert result.normalized_value == "Grocery Store"


def test_trailing_single_amount_is_removed() -> None:
    result = normalize_transaction_description(
        "Grocery Store 42.50"
    )

    assert result.normalized_value == "Grocery Store"


def test_trailing_amount_and_balance_are_removed() -> None:
    result = normalize_transaction_description(
        "Grocery Store 42.50 527.46"
    )

    assert result.normalized_value == "Grocery Store"


def test_three_trailing_numeric_columns_are_removed() -> None:
    result = normalize_transaction_description(
        "Salary Deposit 0.00 1200.00 1727.46"
    )

    assert result.normalized_value == "Salary Deposit"


def test_currency_symbols_are_removed_with_amounts() -> None:
    result = normalize_transaction_description(
        "Online Purchase $25.00 $502.46"
    )

    assert result.normalized_value == "Online Purchase"


def test_dr_and_cr_suffixes_are_removed_with_amounts() -> None:
    debit_result = normalize_transaction_description(
        "ATM Withdrawal 100.00 DR"
    )
    credit_result = normalize_transaction_description(
        "Refund 50.00 CR"
    )

    assert debit_result.normalized_value == "ATM Withdrawal"
    assert credit_result.normalized_value == "Refund"


def test_separators_are_replaced_with_spaces() -> None:
    result = normalize_transaction_description(
        "Card Purchase | Grocery Store"
    )

    assert result.normalized_value == "Card Purchase Grocery Store"


def test_wrapped_description_lines_are_joined() -> None:
    result = join_transaction_description_lines(
        [
            "10/12 Card Purchase",
            "Grocery Store 42.50 527.46",
        ]
    )

    assert (
        result.normalized_value
        == "Card Purchase Grocery Store"
    )


def test_empty_description_is_invalid() -> None:
    result = normalize_transaction_description("   ")

    assert result.normalized_value is None
    assert result.is_valid is False
    assert result.needs_review is True

    assert (
        result.warning
        == "transaction_description_empty"
    )


def test_description_removed_entirely_is_invalid() -> None:
    result = normalize_transaction_description(
        "10/12 42.50 527.46"
    )

    assert result.normalized_value is None
    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_description_missing_after_cleanup"
    )


def test_symbols_only_description_is_invalid() -> None:
    result = normalize_transaction_description(
        "---"
    )

    assert result.normalized_value is None
    assert result.is_valid is False


def test_short_description_requires_review() -> None:
    result = normalize_transaction_description(
        "AB"
    )

    assert result.normalized_value == "AB"
    assert result.is_valid is True
    assert result.needs_review is True

    assert (
        result.warning
        == "transaction_description_too_short"
    )


def test_cleanup_can_keep_leading_date() -> None:
    result = normalize_transaction_description(
        "10/12 Grocery Store",
        remove_leading_date=False,
    )

    assert result.normalized_value == "10/12 Grocery Store"


def test_cleanup_can_keep_trailing_amounts() -> None:
    result = normalize_transaction_description(
        "Grocery Store 42.50",
        remove_trailing_amounts=False,
    )

    assert result.normalized_value == "Grocery Store 42.50"


def test_reference_label_is_standardized() -> None:
    result = normalize_reference_label(
        "Transfer Reference: ABC123"
    )

    assert result == "Transfer Ref ABC123"
