from datetime import date

import pytest

from experiments.transactions.normalize_transaction_dates import (
    normalize_transaction_period_date,
)


@pytest.mark.parametrize(
    ("raw_date", "expected"),
    [
        ("04.07.2026", "2026-07-04"),
        ("10.07.2026", "2026-07-10"),
        ("15.07.2026", "2026-07-15"),
        ("24.07.2026", "2026-07-24"),
        ("31.07.2026", "2026-07-31"),
    ],
)
def test_dmy_complete_dates_resolved_by_statement_period(
    raw_date: str,
    expected: str,
) -> None:
    result = normalize_transaction_period_date(
        raw_date,
        statement_start=date(2026, 7, 1),
        statement_end=date(2026, 7, 31),
        date_order="MDY",
    )

    assert result.normalized_value == expected
    assert result.is_valid is True
    assert result.needs_review is False
    assert result.warning is None


def test_mdy_complete_date_resolved_by_statement_period() -> None:
    result = normalize_transaction_period_date(
        "07/31/2026",
        statement_start=date(2026, 7, 1),
        statement_end=date(2026, 7, 31),
        date_order="DMY",
    )

    assert result.normalized_value == "2026-07-31"
    assert result.is_valid is True
    assert result.needs_review is False


def test_configured_order_is_preserved_when_valid() -> None:
    result = normalize_transaction_period_date(
        "07/08/2026",
        statement_start=date(2026, 7, 1),
        statement_end=date(2026, 8, 31),
        date_order="MDY",
    )

    # Both interpretations could make sense in this broad period,
    # therefore Recon must preserve the configured/default order.
    assert result.normalized_value == "2026-07-08"
    assert result.is_valid is True


def test_partial_dmy_date_can_be_resolved_from_period() -> None:
    result = normalize_transaction_period_date(
        "15.07",
        statement_start=date(2026, 7, 1),
        statement_end=date(2026, 7, 31),
        date_order="MDY",
    )

    assert result.normalized_value == "2026-07-15"
    assert result.is_valid is True
    assert result.needs_review is False