from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Final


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
    (?P<suffix>DR|CR)?
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class NormalizedTransactionBalance:
    raw_value: str
    balance: Decimal | None
    is_valid: bool
    needs_review: bool
    warning: str | None = None

    def as_dict(
        self,
    ) -> dict[str, str | bool | None]:
        return {
            "raw_value": self.raw_value,
            "balance": (
                format(self.balance, "f")
                if self.balance is not None
                else None
            ),
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "warning": self.warning,
        }


def _invalid_balance(
    raw_value: str,
    warning: str,
) -> NormalizedTransactionBalance:
    return NormalizedTransactionBalance(
        raw_value=raw_value,
        balance=None,
        is_valid=False,
        needs_review=True,
        warning=warning,
    )


def normalize_transaction_balance(
    raw_value: str | None,
) -> NormalizedTransactionBalance:
    if raw_value is None:
        return _invalid_balance(
            "",
            "transaction_balance_missing",
        )

    normalized_input = " ".join(
        raw_value.strip().split()
    )

    if not normalized_input:
        return _invalid_balance(
            raw_value,
            "transaction_balance_missing",
        )

    match = BALANCE_PATTERN.fullmatch(
        normalized_input
    )

    if match is None:
        return _invalid_balance(
            raw_value,
            "transaction_balance_unrecognized",
        )

    opening_parenthesis = match.group(
        "opening_parenthesis"
    )
    closing_parenthesis = match.group(
        "closing_parenthesis"
    )

    if bool(opening_parenthesis) != bool(
        closing_parenthesis
    ):
        return _invalid_balance(
            raw_value,
            "transaction_balance_unmatched_parenthesis",
        )

    number_text = match.group("number").replace(
        ",",
        "",
    )

    try:
        value = Decimal(number_text).quantize(
            Decimal("0.01")
        )
    except InvalidOperation:
        return _invalid_balance(
            raw_value,
            "transaction_balance_invalid_number",
        )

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
        return _invalid_balance(
            raw_value,
            "transaction_balance_conflicting_signs",
        )

    if negative_markers > 1:
        return _invalid_balance(
            raw_value,
            "transaction_balance_multiple_negative_markers",
        )

    if negative_markers == 1:
        value = -value

    return NormalizedTransactionBalance(
        raw_value=raw_value,
        balance=value,
        is_valid=True,
        needs_review=False,
        warning=None,
    )