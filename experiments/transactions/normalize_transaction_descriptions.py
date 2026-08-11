from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Iterable


LEADING_DATE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"""
    ^\s*
    (?:
        \d{1,2}[/-]\d{1,2}
        (?:[/-]\d{2,4})?
        |
        \d{4}-\d{1,2}-\d{1,2}
        |
        [A-Za-z]{3,9}\s+\d{1,2}
        (?:,\s*\d{4})?
    )
    \s+
    """,
    re.IGNORECASE | re.VERBOSE,
)

TRAILING_AMOUNT_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"""
    (?:
        ^|\s+
    )
    \(?
    [$£€₨₹]?
    \s*
    [+-]?
    (?:
        \d{1,3}(?:,\d{3})*
        |
        \d+
    )
    (?:\.\d{1,2})?
    \)?
    \s*
    (?:DR|CR)?
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)

MULTIPLE_SPACES_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\s+"
)

SEPARATOR_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\s*[|•·]\s*"
)

DESCRIPTION_ONLY_SYMBOLS_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^[\W_]+$"
)

REFERENCE_LABEL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:REFERENCE|CONFIRMATION|TRACE|REF)\b\s*[:#-]?\s*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class NormalizedTransactionDescription:
    raw_value: str
    normalized_value: str | None
    is_valid: bool
    needs_review: bool
    warning: str | None = None

    def as_dict(
        self,
    ) -> dict[str, str | bool | None]:
        return {
            "raw_value": self.raw_value,
            "normalized_value": self.normalized_value,
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "warning": self.warning,
        }


def _normalize_spaces(value: str) -> str:
    return MULTIPLE_SPACES_PATTERN.sub(
        " ",
        value,
    ).strip()


def _remove_leading_date(value: str) -> str:
    return LEADING_DATE_PATTERN.sub(
        "",
        value,
        count=1,
    )


def _remove_trailing_amounts(
    value: str,
    *,
    maximum_removals: int = 3,
) -> str:
    """
    Remove up to three right-aligned numeric columns.

    Transaction rows commonly end with debit, credit, and running-balance
    values. Limiting removals prevents numeric merchant references from being
    stripped indefinitely.
    """

    cleaned = value

    for _ in range(maximum_removals):
        updated = TRAILING_AMOUNT_PATTERN.sub(
            "",
            cleaned,
            count=1,
        )

        if updated == cleaned:
            break

        cleaned = updated.rstrip()

    return cleaned


def normalize_transaction_description(
    raw_value: str,
    *,
    remove_leading_date: bool = True,
    remove_trailing_amounts: bool = True,
) -> NormalizedTransactionDescription:
    normalized_input = _normalize_spaces(
        raw_value
    )

    if not normalized_input:
        return NormalizedTransactionDescription(
            raw_value=raw_value,
            normalized_value=None,
            is_valid=False,
            needs_review=True,
            warning="transaction_description_empty",
        )

    cleaned = SEPARATOR_PATTERN.sub(
        " ",
        normalized_input,
    )

    if remove_leading_date:
        cleaned = _remove_leading_date(cleaned)

    if remove_trailing_amounts:
        cleaned = _remove_trailing_amounts(cleaned)

    cleaned = _normalize_spaces(cleaned)
    cleaned = cleaned.strip(" -:;|")

    if not cleaned:
        return NormalizedTransactionDescription(
            raw_value=raw_value,
            normalized_value=None,
            is_valid=False,
            needs_review=True,
            warning="transaction_description_missing_after_cleanup",
        )

    if DESCRIPTION_ONLY_SYMBOLS_PATTERN.fullmatch(
        cleaned
    ):
        return NormalizedTransactionDescription(
            raw_value=raw_value,
            normalized_value=None,
            is_valid=False,
            needs_review=True,
            warning="transaction_description_symbols_only",
        )

    warning: str | None = None
    needs_review = False

    if len(cleaned) < 3:
        warning = "transaction_description_too_short"
        needs_review = True

    return NormalizedTransactionDescription(
        raw_value=raw_value,
        normalized_value=cleaned,
        is_valid=True,
        needs_review=needs_review,
        warning=warning,
    )


def join_transaction_description_lines(
    lines: Iterable[str],
) -> NormalizedTransactionDescription:
    """
    Join wrapped OCR or PDF description lines before cleanup.
    """

    normalized_lines = [
        _normalize_spaces(str(line))
        for line in lines
        if _normalize_spaces(str(line))
    ]

    if not normalized_lines:
        return NormalizedTransactionDescription(
            raw_value="",
            normalized_value=None,
            is_valid=False,
            needs_review=True,
            warning="transaction_description_empty",
        )

    raw_value = " ".join(normalized_lines)

    return normalize_transaction_description(
        raw_value,
        remove_leading_date=True,
        remove_trailing_amounts=True,
    )


def normalize_reference_label(
    description: str,
) -> str:
    """
    Standardize reference labels without deleting the reference value.
    """

    return _normalize_spaces(
        REFERENCE_LABEL_PATTERN.sub(
            "Ref ",
            description,
        )
    )