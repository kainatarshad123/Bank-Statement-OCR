from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Final


CURRENCY_SYMBOLS: Final[dict[str, str]] = {
    "$": "USD",
    "£": "GBP",
    "€": "EUR",
    "₨": "PKR",
    "₹": "INR",
}

BALANCE_PATTERN: Final[re.Pattern[str]] = re.compile(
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
    (?P<suffix>CR|DR)?
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class NormalizedBalance:
    raw_value: str
    decimal_value: Decimal | None
    normalized_value: str | None
    currency: str | None
    is_valid: bool
    needs_review: bool
    warning: str | None = None

    def as_dict(self) -> dict[str, str | bool | None]:
        return {
            "raw_value": self.raw_value,
            "decimal_value": (
                format(self.decimal_value, "f")
                if self.decimal_value is not None
                else None
            ),
            "normalized_value": self.normalized_value,
            "currency": self.currency,
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "warning": self.warning,
        }


@dataclass(frozen=True)
class BalanceValidationResult:
    opening_balance: NormalizedBalance
    closing_balance: NormalizedBalance
    balance_change: Decimal | None
    is_valid: bool
    needs_review: bool
    warnings: tuple[str, ...]

    def as_dict(
        self,
    ) -> dict[str, object]:
        return {
            "opening_balance": self.opening_balance.as_dict(),
            "closing_balance": self.closing_balance.as_dict(),
            "balance_change": (
                format(self.balance_change, "f")
                if self.balance_change is not None
                else None
            ),
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "warnings": list(self.warnings),
        }


def _invalid_balance(
    raw_value: str,
    warning: str,
) -> NormalizedBalance:
    return NormalizedBalance(
        raw_value=raw_value,
        decimal_value=None,
        normalized_value=None,
        currency=None,
        is_valid=False,
        needs_review=True,
        warning=warning,
    )


def normalize_statement_balance(
    raw_value: str,
    *,
    expected_currency: str | None = None,
) -> NormalizedBalance:
    """
    Parse one balance while preserving decimal precision.

    Supported examples:

    $1,234.56
    -45.20
    (120.00)
    250.00 CR
    75.00 DR
    """

    normalized_input = " ".join(raw_value.strip().split())

    if not normalized_input:
        return _invalid_balance(
            raw_value,
            "balance_empty",
        )

    match = BALANCE_PATTERN.fullmatch(normalized_input)

    if match is None:
        return _invalid_balance(
            raw_value,
            "balance_unrecognized",
        )

    opening_parenthesis = match.group("opening_parenthesis")
    closing_parenthesis = match.group("closing_parenthesis")

    if bool(opening_parenthesis) != bool(closing_parenthesis):
        return _invalid_balance(
            raw_value,
            "balance_unmatched_parenthesis",
        )

    number_text = match.group("number").replace(",", "")
    sign = match.group("sign")
    suffix = (match.group("suffix") or "").upper()
    currency_symbol = match.group("currency_symbol")

    try:
        value = Decimal(number_text)
    except InvalidOperation:
        return _invalid_balance(
            raw_value,
            "balance_invalid_number",
        )

    negative_markers = 0

    if sign == "-":
        negative_markers += 1

    if opening_parenthesis and closing_parenthesis:
        negative_markers += 1

    if suffix == "DR":
        negative_markers += 1

    if suffix == "CR" and negative_markers:
        return _invalid_balance(
            raw_value,
            "balance_conflicting_signs",
        )

    if negative_markers > 1:
        return _invalid_balance(
            raw_value,
            "balance_multiple_negative_markers",
        )

    if negative_markers == 1:
        value = -value

    currency = (
        CURRENCY_SYMBOLS.get(currency_symbol)
        if currency_symbol
        else expected_currency
    )

    warning: str | None = None
    needs_review = False

    if currency_symbol and expected_currency:
        symbol_currency = CURRENCY_SYMBOLS.get(currency_symbol)

        if symbol_currency != expected_currency:
            warning = "balance_currency_mismatch"
            needs_review = True

    if currency is None:
        warning = warning or "balance_currency_missing"
        needs_review = True

    normalized_value = format(
        value.quantize(Decimal("0.01")),
        "f",
    )

    return NormalizedBalance(
        raw_value=raw_value,
        decimal_value=value.quantize(Decimal("0.01")),
        normalized_value=normalized_value,
        currency=currency,
        is_valid=True,
        needs_review=needs_review,
        warning=warning,
    )


def validate_statement_balances(
    opening_raw: str,
    closing_raw: str,
    *,
    expected_currency: str | None = None,
) -> BalanceValidationResult:
    opening = normalize_statement_balance(
        opening_raw,
        expected_currency=expected_currency,
    )
    closing = normalize_statement_balance(
        closing_raw,
        expected_currency=expected_currency,
    )

    warnings: list[str] = []

    for prefix, balance in (
        ("opening", opening),
        ("closing", closing),
    ):
        if balance.warning:
            warnings.append(
                f"{prefix}_{balance.warning}"
            )

    balance_change: Decimal | None = None

    if (
        opening.decimal_value is not None
        and closing.decimal_value is not None
    ):
        balance_change = (
            closing.decimal_value
            - opening.decimal_value
        ).quantize(Decimal("0.01"))

    is_valid = opening.is_valid and closing.is_valid
    needs_review = (
        not is_valid
        or opening.needs_review
        or closing.needs_review
    )

    return BalanceValidationResult(
        opening_balance=opening,
        closing_balance=closing,
        balance_change=balance_change,
        is_valid=is_valid,
        needs_review=needs_review,
        warnings=tuple(dict.fromkeys(warnings)),
    )