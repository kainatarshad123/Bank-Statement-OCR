from __future__ import annotations

from decimal import Decimal

from evaluation_tools.field_comparison import (
    compare_amount,
    compare_exact,
    compare_text,
    normalize_decimal,
    normalize_text,
)


def test_normalize_text() -> None:
    assert normalize_text("  Salary   CREDIT ") == "salary credit"
    assert normalize_text(None) == ""


def test_normalize_decimal() -> None:
    assert normalize_decimal("1,250.00") == Decimal("1250.00")
    assert normalize_decimal(None) is None
    assert normalize_decimal("invalid") is None


def test_compare_exact_match() -> None:
    result = compare_exact("currency", "PKR", "PKR")

    assert result.matched is True
    assert result.score == 1.0
    assert result.reason == "exact_match"


def test_compare_exact_mismatch() -> None:
    result = compare_exact("currency", "PKR", "USD")

    assert result.matched is False
    assert result.score == 0.0


def test_compare_text_passes_normalized_match() -> None:
    result = compare_text(
        "description",
        "Utility Bill Payment",
        " utility   bill payment ",
    )

    assert result.matched is True
    assert result.score == 1.0


def test_compare_text_fails_low_similarity() -> None:
    result = compare_text(
        "description",
        "Salary Credit",
        "ATM Withdrawal",
        threshold=0.85,
    )

    assert result.matched is False


def test_compare_amount_within_tolerance() -> None:
    result = compare_amount(
        "balance",
        "12500.00",
        "12500.01",
        tolerance=Decimal("0.01"),
    )

    assert result.matched is True


def test_compare_amount_outside_tolerance() -> None:
    result = compare_amount(
        "balance",
        "12500.00",
        "12500.02",
        tolerance=Decimal("0.01"),
    )

    assert result.matched is False


def test_compare_amount_both_missing() -> None:
    result = compare_amount("debit", None, None)

    assert result.matched is True
    assert result.reason == "both_missing"
