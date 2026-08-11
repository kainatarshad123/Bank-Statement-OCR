from __future__ import annotations

from datetime import date

from experiments.transactions.normalize_transaction_dates import (
    normalize_transaction_date,
    normalize_transaction_period_date,
)


def test_complete_iso_date_is_preserved() -> None:
    result = normalize_transaction_date(
        "2025-10-12"
    )

    assert result.normalized_value == "2025-10-12"
    assert result.year_source == "source"
    assert result.is_valid is True
    assert result.needs_review is False


def test_complete_numeric_date_is_normalized() -> None:
    result = normalize_transaction_date(
        "10/12/2025"
    )

    assert result.normalized_value == "2025-10-12"
    assert result.year_source == "source"


def test_complete_month_name_date_is_normalized() -> None:
    result = normalize_transaction_date(
        "October 12, 2025"
    )

    assert result.normalized_value == "2025-10-12"


def test_partial_date_uses_statement_year() -> None:
    result = normalize_transaction_date(
        "10/12",
        statement_year=2025,
    )

    assert result.normalized_value == "2025-10-12"
    assert result.year_source == "statement"
    assert result.needs_review is False


def test_partial_month_name_uses_statement_year() -> None:
    result = normalize_transaction_date(
        "Oct 12",
        statement_year=2025,
    )

    assert result.normalized_value == "2025-10-12"


def test_partial_date_without_year_requires_review() -> None:
    result = normalize_transaction_date(
        "10/12"
    )

    assert result.normalized_value is None
    assert result.is_valid is True
    assert result.needs_review is True
    assert result.warning == "transaction_date_year_missing"


def test_fallback_year_is_marked_for_review() -> None:
    result = normalize_transaction_date(
        "10/12",
        fallback_year=2025,
    )

    assert result.normalized_value == "2025-10-12"
    assert result.year_source == "fallback"
    assert result.needs_review is True

    assert (
        result.warning
        == "transaction_date_fallback_year_used"
    )


def test_empty_date_is_invalid() -> None:
    result = normalize_transaction_date("")

    assert result.normalized_value is None
    assert result.is_valid is False
    assert result.warning == "transaction_date_empty"


def test_unrecognized_date_is_invalid() -> None:
    result = normalize_transaction_date(
        "not-a-date",
        statement_year=2025,
    )

    assert result.normalized_value is None
    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_date_unrecognized"
    )


def test_same_year_statement_period_date() -> None:
    result = normalize_transaction_period_date(
        "10/20",
        statement_start=date(2025, 10, 10),
        statement_end=date(2025, 11, 9),
    )

    assert result.normalized_value == "2025-10-20"
    assert result.year_source == "statement_period"
    assert result.is_valid is True


def test_cross_year_december_date() -> None:
    result = normalize_transaction_period_date(
        "12/20",
        statement_start=date(2025, 12, 15),
        statement_end=date(2026, 1, 14),
    )

    assert result.normalized_value == "2025-12-20"
    assert result.is_valid is True


def test_cross_year_january_date() -> None:
    result = normalize_transaction_period_date(
        "01/05",
        statement_start=date(2025, 12, 15),
        statement_end=date(2026, 1, 14),
    )

    assert result.normalized_value == "2026-01-05"
    assert result.is_valid is True


def test_date_outside_statement_period_is_rejected() -> None:
    result = normalize_transaction_period_date(
        "11/01",
        statement_start=date(2025, 12, 15),
        statement_end=date(2026, 1, 14),
    )

    assert result.normalized_value is None
    assert result.is_valid is False

    assert (
        result.warning
        == "transaction_date_outside_statement_period"
    )


def test_complete_date_outside_period_requires_review() -> None:
    result = normalize_transaction_period_date(
        "2025-09-01",
        statement_start=date(2025, 10, 10),
        statement_end=date(2025, 11, 9),
    )

    assert result.normalized_value == "2025-09-01"
    assert result.is_valid is False
    assert result.needs_review is True

    assert (
        result.warning
        == "transaction_date_outside_statement_period"
    )

def test_normalizes_complete_dmy_date() -> None:
    result = normalize_transaction_date(
        "02/10/2022",
        date_order="DMY",
    )

    assert result.normalized_value == "2022-10-02"
    assert result.is_valid is True
    assert result.needs_review is False


def test_normalizes_dmy_date_with_day_above_twelve() -> None:
    result = normalize_transaction_date(
        "13/10/2022",
        date_order="DMY",
    )

    assert result.normalized_value == "2022-10-13"
    assert result.is_valid is True


def test_existing_default_remains_mdy() -> None:
    result = normalize_transaction_date(
        "02/10/2022",
    )

    assert result.normalized_value == "2022-02-10"