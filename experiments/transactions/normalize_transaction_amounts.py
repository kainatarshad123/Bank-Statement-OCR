from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Final


AMOUNT_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"""
    ^\s*
    (?P<opening_parenthesis>\()?
    (?P<currency_symbol>[$£€₨₹])?
    \s*
    (?P<sign>[+-])?
    \s*
    (?P<number>
        (?:
            \d{1,3}(?:,\d{3})*
            |
            \d+
        )
        (?:\.\d{1,2})?
    )
    \s*
    (?P<closing_parenthesis>\))?
    \s*
    (?P<suffix>DR|CR)?
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class NormalizedTransactionAmount:
    raw_value: str
    amount: Decimal | None
    debit: Decimal | None
    credit: Decimal | None
    transaction_type: str
    is_valid: bool
    needs_review: bool
    warning: str | None = None

    def as_dict(
        self,
    ) -> dict[str, str | bool | None]:
        return {
            "raw_value": self.raw_value,
            "amount": _decimal_to_string(self.amount),
            "debit": _decimal_to_string(self.debit),
            "credit": _decimal_to_string(self.credit),
            "transaction_type": self.transaction_type,
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "warning": self.warning,
        }


def _decimal_to_string(
    value: Decimal | None,
) -> str | None:
    if value is None:
        return None

    return format(value, "f")


def _invalid_amount(
    raw_value: str,
    warning: str,
) -> NormalizedTransactionAmount:
    return NormalizedTransactionAmount(
        raw_value=raw_value,
        amount=None,
        debit=None,
        credit=None,
        transaction_type="unknown",
        is_valid=False,
        needs_review=True,
        warning=warning,
    )


def _parse_amount_value(
    raw_value: str,
) -> tuple[Decimal | None, str | None]:
    normalized_input = " ".join(
        raw_value.strip().split()
    )

    if not normalized_input:
        return None, "transaction_amount_empty"

    match = AMOUNT_PATTERN.fullmatch(
        normalized_input
    )

    if match is None:
        return None, "transaction_amount_unrecognized"

    opening_parenthesis = match.group(
        "opening_parenthesis"
    )
    closing_parenthesis = match.group(
        "closing_parenthesis"
    )

    if bool(opening_parenthesis) != bool(
        closing_parenthesis
    ):
        return None, "transaction_amount_unmatched_parenthesis"

    number_text = match.group("number").replace(
        ",",
        "",
    )

    try:
        value = Decimal(number_text).quantize(
            Decimal("0.01")
        )
    except InvalidOperation:
        return None, "transaction_amount_invalid_number"

    sign = match.group("sign")
    suffix = (match.group("suffix") or "").upper()

    negative_markers = 0

    if sign == "-":
        negative_markers += 1

    if opening_parenthesis and closing_parenthesis:
        negative_markers += 1

    if suffix == "DR":
        negative_markers += 1

    if suffix == "CR" and negative_markers:
        return None, "transaction_amount_conflicting_signs"

    if negative_markers > 1:
        return None, "transaction_amount_multiple_negative_markers"

    if negative_markers == 1:
        value = -value

    return value, None


def normalize_signed_transaction_amount(
    raw_value: str,
) -> NormalizedTransactionAmount:
    """
    Normalize a single signed transaction amount.

    Positive values are treated as credits. Negative values are treated as
    debits. Unsigned positive values are valid but require review because
    some bank layouts use unsigned debit columns.
    """

    value, warning = _parse_amount_value(raw_value)

    if value is None:
        return _invalid_amount(
            raw_value,
            warning or "transaction_amount_invalid",
        )

    normalized_input = raw_value.upper()
    has_explicit_credit = (
        "CR" in normalized_input
        or raw_value.strip().startswith("+")
    )
    has_explicit_debit = (
        "DR" in normalized_input
        or raw_value.strip().startswith("-")
        or (
            raw_value.strip().startswith("(")
            and raw_value.strip().endswith(")")
        )
    )

    if value < 0 or has_explicit_debit:
        debit = abs(value)

        return NormalizedTransactionAmount(
            raw_value=raw_value,
            amount=debit,
            debit=debit,
            credit=None,
            transaction_type="debit",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    if has_explicit_credit:
        return NormalizedTransactionAmount(
            raw_value=raw_value,
            amount=value,
            debit=None,
            credit=value,
            transaction_type="credit",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    return NormalizedTransactionAmount(
        raw_value=raw_value,
        amount=value,
        debit=None,
        credit=value,
        transaction_type="credit",
        is_valid=True,
        needs_review=True,
        warning="transaction_amount_unsigned_positive",
    )


def normalize_debit_credit_columns(
    debit_raw: str | None,
    credit_raw: str | None,
) -> NormalizedTransactionAmount:
    """
    Normalize layouts that provide separate debit and credit columns.
    """

    debit_text = (debit_raw or "").strip()
    credit_text = (credit_raw or "").strip()

    if not debit_text and not credit_text:
        return _invalid_amount(
            "",
            "transaction_amount_missing",
        )

    if debit_text and credit_text:
        return _invalid_amount(
            f"{debit_text} | {credit_text}",
            "transaction_has_both_debit_and_credit",
        )

    if debit_text:
        value, warning = _parse_amount_value(
            debit_text
        )

        if value is None:
            return _invalid_amount(
                debit_text,
                warning or "transaction_debit_invalid",
            )

        debit = abs(value)

        return NormalizedTransactionAmount(
            raw_value=debit_text,
            amount=debit,
            debit=debit,
            credit=None,
            transaction_type="debit",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    value, warning = _parse_amount_value(
        credit_text
    )

    if value is None:
        return _invalid_amount(
            credit_text,
            warning or "transaction_credit_invalid",
        )

    credit = abs(value)

    return NormalizedTransactionAmount(
        raw_value=credit_text,
        amount=credit,
        debit=None,
        credit=credit,
        transaction_type="credit",
        is_valid=True,
        needs_review=False,
        warning=None,
    )