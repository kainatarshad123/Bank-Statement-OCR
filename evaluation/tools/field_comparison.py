from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from typing import Any


@dataclass(frozen=True)
class FieldComparison:
    field_name: str
    expected: Any
    actual: Any
    matched: bool
    score: float
    reason: str


def normalize_text(value: Any) -> str:
    if value is None:
        return ""

    return " ".join(str(value).strip().lower().split())


def normalize_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None

    text = str(value).strip().replace(",", "")

    if not text:
        return None

    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def compare_exact(
    field_name: str,
    expected: Any,
    actual: Any,
) -> FieldComparison:
    matched = expected == actual

    return FieldComparison(
        field_name=field_name,
        expected=expected,
        actual=actual,
        matched=matched,
        score=1.0 if matched else 0.0,
        reason="exact_match" if matched else "value_mismatch",
    )


def compare_text(
    field_name: str,
    expected: Any,
    actual: Any,
    threshold: float = 0.85,
) -> FieldComparison:
    expected_normalized = normalize_text(expected)
    actual_normalized = normalize_text(actual)

    score = SequenceMatcher(
        None,
        expected_normalized,
        actual_normalized,
    ).ratio()

    matched = score >= threshold

    return FieldComparison(
        field_name=field_name,
        expected=expected,
        actual=actual,
        matched=matched,
        score=score,
        reason=(
            "text_similarity_pass"
            if matched
            else "text_similarity_fail"
        ),
    )


def compare_amount(
    field_name: str,
    expected: Any,
    actual: Any,
    tolerance: Decimal = Decimal("0.01"),
) -> FieldComparison:
    expected_decimal = normalize_decimal(expected)
    actual_decimal = normalize_decimal(actual)

    if expected_decimal is None and actual_decimal is None:
        return FieldComparison(
            field_name=field_name,
            expected=expected,
            actual=actual,
            matched=True,
            score=1.0,
            reason="both_missing",
        )

    if expected_decimal is None or actual_decimal is None:
        return FieldComparison(
            field_name=field_name,
            expected=expected,
            actual=actual,
            matched=False,
            score=0.0,
            reason="missing_or_invalid_amount",
        )

    difference = abs(expected_decimal - actual_decimal)
    matched = difference <= tolerance

    return FieldComparison(
        field_name=field_name,
        expected=expected,
        actual=actual,
        matched=matched,
        score=1.0 if matched else 0.0,
        reason=(
            "amount_within_tolerance"
            if matched
            else "amount_outside_tolerance"
        ),
    )
