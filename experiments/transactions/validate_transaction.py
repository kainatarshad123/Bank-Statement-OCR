from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from experiments.transactions.normalize_transaction_amounts import (
    NormalizedTransactionAmount,
)
from experiments.transactions.normalize_transaction_balances import (
    NormalizedTransactionBalance,
)
from experiments.transactions.normalize_transaction_dates import (
    NormalizedTransactionDate,
)
from experiments.transactions.normalize_transaction_descriptions import (
    NormalizedTransactionDescription,
)


@dataclass(frozen=True)
class TransactionValidationResult:
    is_valid: bool
    needs_review: bool
    status: str
    warnings: tuple[str, ...]

    def as_dict(
        self,
    ) -> dict[str, bool | str | list[str]]:
        return {
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "status": self.status,
            "warnings": list(self.warnings),
        }


INVALID_TRANSACTION_WARNINGS = {
    "transaction_date_empty",
    "transaction_date_unrecognized",
    "transaction_description_empty",
    "transaction_description_missing_after_cleanup",
    "transaction_description_symbols_only",
    "transaction_amount_empty",
    "transaction_amount_missing",
    "transaction_amount_unrecognized",
    "transaction_amount_invalid_number",
    "transaction_amount_unmatched_parenthesis",
    "transaction_amount_conflicting_signs",
    "transaction_amount_multiple_negative_markers",
    "transaction_has_both_debit_and_credit",
}

REVIEW_TRANSACTION_WARNINGS = {
    "transaction_date_year_missing",
    "transaction_date_fallback_year_used",
    "transaction_date_ambiguous",
    "transaction_date_outside_statement_period",
    "transaction_description_too_short",
    "transaction_amount_unsigned_positive",
    "transaction_balance_missing",
    "transaction_balance_unrecognized",
    "transaction_balance_invalid_number",
    "transaction_balance_unmatched_parenthesis",
    "transaction_balance_conflicting_signs",
    "transaction_balance_multiple_negative_markers",
    "transaction_currency_missing",
    "transaction_source_low_confidence",
    "transaction_amount_mismatch",
    "transaction_type_amount_mismatch",
}


def normalize_transaction_warnings(
    warnings: Iterable[str],
) -> list[str]:
    """
    Deduplicate transaction warnings while preserving their original order.
    """

    normalized: list[str] = []

    for warning in warnings:
        cleaned = str(warning).strip()

        if cleaned and cleaned not in normalized:
            normalized.append(cleaned)

    return normalized


def _amount_values_match(
    amount_result: NormalizedTransactionAmount,
) -> bool:
    if amount_result.amount is None:
        return False

    if amount_result.transaction_type == "debit":
        return (
            amount_result.debit == amount_result.amount
            and amount_result.credit is None
        )

    if amount_result.transaction_type == "credit":
        return (
            amount_result.credit == amount_result.amount
            and amount_result.debit is None
        )

    return (
        amount_result.debit is None
        and amount_result.credit is None
    )


def _append_warning(
    warnings: list[str],
    warning: str | None,
) -> None:
    if warning and warning not in warnings:
        warnings.append(warning)


def validate_normalized_transaction(
    *,
    date_result: NormalizedTransactionDate,
    description_result: NormalizedTransactionDescription,
    amount_result: NormalizedTransactionAmount,
    balance_result: NormalizedTransactionBalance,
    currency: str | None,
    source_confidence: float,
) -> TransactionValidationResult:
    """
    Validate the normalized components of one transaction.

    Missing or malformed core fields make the transaction invalid. Less
    severe uncertainty, such as a missing year or missing running balance,
    requires review without discarding the transaction.
    """

    if not 0.0 <= source_confidence <= 1.0:
        raise ValueError(
            "source_confidence must be between 0.0 and 1.0."
        )

    warnings: list[str] = []

    _append_warning(warnings, date_result.warning)
    _append_warning(warnings, description_result.warning)
    _append_warning(warnings, amount_result.warning)
    _append_warning(warnings, balance_result.warning)

    if not currency:
        _append_warning(
            warnings,
            "transaction_currency_missing",
        )

    if source_confidence < 0.60:
        _append_warning(
            warnings,
            "transaction_source_low_confidence",
        )

    if (
        amount_result.is_valid
        and not _amount_values_match(amount_result)
    ):
        _append_warning(
            warnings,
            "transaction_amount_mismatch",
        )

    if (
        amount_result.transaction_type == "debit"
        and amount_result.debit is None
    ):
        _append_warning(
            warnings,
            "transaction_type_amount_mismatch",
        )

    if (
        amount_result.transaction_type == "credit"
        and amount_result.credit is None
    ):
        _append_warning(
            warnings,
            "transaction_type_amount_mismatch",
        )

    warnings = normalize_transaction_warnings(
        warnings
    )

    core_is_valid = (
        date_result.is_valid
        and description_result.is_valid
        and amount_result.is_valid
    )

    contains_invalid_warning = any(
        warning in INVALID_TRANSACTION_WARNINGS
        for warning in warnings
    )

    if not core_is_valid or contains_invalid_warning:
        return TransactionValidationResult(
            is_valid=False,
            needs_review=True,
            status="invalid",
            warnings=tuple(warnings),
        )

    requires_review = (
        date_result.needs_review
        or description_result.needs_review
        or amount_result.needs_review
        or balance_result.needs_review
        or any(
            warning in REVIEW_TRANSACTION_WARNINGS
            for warning in warnings
        )
    )

    if requires_review:
        return TransactionValidationResult(
            is_valid=True,
            needs_review=True,
            status="review_required",
            warnings=tuple(warnings),
        )

    return TransactionValidationResult(
        is_valid=True,
        needs_review=False,
        status="valid",
        warnings=tuple(warnings),
    )


def calculate_transaction_confidence(
    *,
    source_confidence: float,
    date_confidence: float,
    description_confidence: float,
    amount_confidence: float,
    balance_confidence: float | None = None,
) -> float:
    """
    Calculate a weighted transaction confidence score.

    Date, description, and amount are core fields. Running balance is useful
    but optional, so it receives a lower weight.
    """

    confidence_values = {
        "source": source_confidence,
        "date": date_confidence,
        "description": description_confidence,
        "amount": amount_confidence,
    }

    if balance_confidence is not None:
        confidence_values["balance"] = balance_confidence

    for field_name, confidence in confidence_values.items():
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(
                f"{field_name}_confidence must be between 0.0 and 1.0."
            )

    weighted_total = (
        Decimal(str(source_confidence)) * Decimal("0.25")
        + Decimal(str(date_confidence)) * Decimal("0.20")
        + Decimal(str(description_confidence)) * Decimal("0.20")
        + Decimal(str(amount_confidence)) * Decimal("0.30")
    )

    total_weight = Decimal("0.95")

    if balance_confidence is not None:
        weighted_total += (
            Decimal(str(balance_confidence))
            * Decimal("0.05")
        )
        total_weight += Decimal("0.05")

    return round(
        float(weighted_total / total_weight),
        4,
    )