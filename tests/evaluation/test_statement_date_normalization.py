from __future__ import annotations

from experiments.metadata.normalize_statement_dates import (
    normalize_statement_date,
    normalize_statement_period,
)


def test_complete_month_name_date_is_normalized() -> None:
    result = normalize_statement_date(
        "October 10, 2026"
    )

    assert result.iso_value == "2026-10-10"
    assert result.is_complete is True
    assert result.needs_review is False
    assert result.warning is None


def test_complete_numeric_date_is_normalized() -> None:
    result = normalize_statement_date(
        "10/31/2026"
    )

    assert result.iso_value == "2026-10-31"
    assert result.year == 2026
    assert result.month == 10
    assert result.day == 31


def test_partial_date_does_not_guess_year() -> None:
    result = normalize_statement_date(
        "October 10"
    )

    assert result.iso_value is None
    assert result.year is None
    assert result.month == 10
    assert result.day == 10
    assert result.needs_review is True
    assert result.warning == "statement_date_year_missing"


def test_partial_date_can_use_trusted_year() -> None:
    result = normalize_statement_date(
        "October 10",
        inferred_year=2026,
    )

    assert result.iso_value == "2026-10-10"
    assert result.is_complete is True
    assert result.needs_review is False


def test_period_without_year_remains_unresolved() -> None:
    start, end, warnings = normalize_statement_period(
        "October 10",
        "November 9",
    )

    assert start.iso_value is None
    assert end.iso_value is None
    assert "statement_date_year_missing" in warnings


def test_period_uses_end_year_for_same_year_period() -> None:
    start, end, warnings = normalize_statement_period(
        "October 10",
        "November 9",
        inferred_end_year=2026,
    )

    assert start.iso_value == "2026-10-10"
    assert end.iso_value == "2026-11-09"
    assert warnings == []


def test_period_crossing_new_year_is_resolved() -> None:
    start, end, warnings = normalize_statement_period(
        "December 15",
        "January 14",
        inferred_end_year=2026,
    )

    assert start.iso_value == "2025-12-15"
    assert end.iso_value == "2026-01-14"
    assert warnings == []


def test_invalid_date_requires_review() -> None:
    result = normalize_statement_date(
        "February 31, 2026"
    )

    assert result.iso_value is None
    assert result.needs_review is True
    assert result.warning == "statement_date_unrecognized"


def test_empty_date_requires_review() -> None:
    result = normalize_statement_date("")

    assert result.iso_value is None
    assert result.warning == "statement_date_empty"
