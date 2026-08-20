from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Final


MDY_COMPLETE_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m-%d-%Y",
    "%m.%d.%Y",
    "%m/%d/%y",
    "%m-%d-%y",
    "%m.%d.%y",
    "%B %d, %Y",
    "%B %d %Y",
    "%b %d, %Y",
    "%b %d %Y",
)

DMY_COMPLETE_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d.%m.%y",
    "%d %B %Y",
    "%d %b %Y",
)

MDY_PARTIAL_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%m/%d",
    "%m-%d",
    "%m.%d",
    "%B %d",
    "%b %d",
)

DMY_PARTIAL_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%d/%m",
    "%d-%m",
    "%d.%m",
    "%d %B",
    "%d %b",
)


@dataclass(frozen=True)
class NormalizedTransactionDate:
    raw_value: str
    normalized_value: str | None
    year_source: str | None
    is_valid: bool
    needs_review: bool
    warning: str | None = None

    def as_dict(self) -> dict[str, str | bool | None]:
        return {
            "raw_value": self.raw_value,
            "normalized_value": self.normalized_value,
            "year_source": self.year_source,
            "is_valid": self.is_valid,
            "needs_review": self.needs_review,
            "warning": self.warning,
        }


def _validate_date_order(date_order: str) -> None:
    if date_order not in {"MDY", "DMY"}:
        raise ValueError(
            "date_order must be 'MDY' or 'DMY'."
        )


def _alternate_date_order(date_order: str) -> str:
    """
    Return the opposite supported numeric date order.
    """

    _validate_date_order(date_order)

    return (
        "DMY"
        if date_order == "MDY"
        else "MDY"
    )


def _parse_complete_date(
    raw_value: str,
    *,
    date_order: str,
) -> date | None:
    formats = (
        DMY_COMPLETE_DATE_FORMATS
        if date_order == "DMY"
        else MDY_COMPLETE_DATE_FORMATS
    )

    for date_format in formats:
        try:
            return datetime.strptime(
                raw_value,
                date_format,
            ).date()
        except ValueError:
            continue

    return None


def _parse_partial_date(
    raw_value: str,
    year: int,
    *,
    date_order: str,
) -> date | None:
    temporary_year = 2000

    formats = (
        DMY_PARTIAL_DATE_FORMATS
        if date_order == "DMY"
        else MDY_PARTIAL_DATE_FORMATS
    )

    for date_format in formats:
        try:
            parsed = datetime.strptime(
                f"{raw_value} {temporary_year}",
                f"{date_format} %Y",
            )

            return date(
                year,
                parsed.month,
                parsed.day,
            )
        except ValueError:
            continue

    return None


def _is_within_statement_period(
    candidate: date,
    *,
    statement_start: date,
    statement_end: date,
) -> bool:
    return (
        statement_start
        <= candidate
        <= statement_end
    )


def _partial_period_candidates(
    raw_value: str,
    *,
    statement_start: date,
    statement_end: date,
    date_order: str,
) -> list[date]:
    candidate_years = {
        statement_start.year,
        statement_end.year,
    }

    candidates: list[date] = []

    for candidate_year in candidate_years:
        candidate = _parse_partial_date(
            raw_value,
            candidate_year,
            date_order=date_order,
        )

        if (
            candidate is not None
            and _is_within_statement_period(
                candidate,
                statement_start=statement_start,
                statement_end=statement_end,
            )
            and candidate not in candidates
        ):
            candidates.append(candidate)

    return candidates


def normalize_transaction_date(
    raw_value: str,
    *,
    statement_year: int | None = None,
    fallback_year: int | None = None,
    date_order: str = "MDY",
) -> NormalizedTransactionDate:
    _validate_date_order(date_order)

    normalized_input = " ".join(
        raw_value.strip().split()
    )

    if not normalized_input:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=None,
            year_source=None,
            is_valid=False,
            needs_review=True,
            warning="transaction_date_empty",
        )

    complete_date = _parse_complete_date(
        normalized_input,
        date_order=date_order,
    )

    if complete_date is not None:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=complete_date.isoformat(),
            year_source="source",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    trusted_year: int | None = None
    year_source: str | None = None

    if statement_year is not None:
        trusted_year = statement_year
        year_source = "statement"
    elif fallback_year is not None:
        trusted_year = fallback_year
        year_source = "fallback"

    if trusted_year is None:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=None,
            year_source=None,
            is_valid=True,
            needs_review=True,
            warning="transaction_date_year_missing",
        )

    partial_date = _parse_partial_date(
        normalized_input,
        trusted_year,
        date_order=date_order,
    )

    if partial_date is None:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=None,
            year_source=year_source,
            is_valid=False,
            needs_review=True,
            warning="transaction_date_unrecognized",
        )

    return NormalizedTransactionDate(
        raw_value=raw_value,
        normalized_value=partial_date.isoformat(),
        year_source=year_source,
        is_valid=True,
        needs_review=year_source == "fallback",
        warning=(
            "transaction_date_fallback_year_used"
            if year_source == "fallback"
            else None
        ),
    )


def normalize_transaction_period_date(
    raw_value: str,
    *,
    statement_start: date,
    statement_end: date,
    date_order: str = "MDY",
) -> NormalizedTransactionDate:
    """
    Normalize a transaction date when the statement period is known.

    The configured date order remains authoritative when it produces
    a valid date inside the statement period.

    If that interpretation fails or falls outside the statement
    period, Recon tries the opposite numeric date order. The alternate
    interpretation is accepted only when it produces a date inside
    the known statement period.

    This allows evidence such as a July statement period to resolve:

        04.07.2026

    as 4 July rather than 7 April, without hardcoding any country,
    language, bank, or document template.
    """

    _validate_date_order(date_order)

    normalized_input = " ".join(
        raw_value.strip().split()
    )

    if not normalized_input:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=None,
            year_source=None,
            is_valid=False,
            needs_review=True,
            warning="transaction_date_empty",
        )

    alternate_order = _alternate_date_order(
        date_order
    )

    # --------------------------------------------------------
    # Complete dates
    # --------------------------------------------------------

    primary_complete = _parse_complete_date(
        normalized_input,
        date_order=date_order,
    )

    if (
        primary_complete is not None
        and _is_within_statement_period(
            primary_complete,
            statement_start=statement_start,
            statement_end=statement_end,
        )
    ):
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=primary_complete.isoformat(),
            year_source="source",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    alternate_complete = _parse_complete_date(
        normalized_input,
        date_order=alternate_order,
    )

    if (
        alternate_complete is not None
        and _is_within_statement_period(
            alternate_complete,
            statement_start=statement_start,
            statement_end=statement_end,
        )
    ):
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=alternate_complete.isoformat(),
            year_source="source",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    # Preserve the old diagnostic behavior when the configured order
    # produced a real date, but that date is outside the statement.
    if primary_complete is not None:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=primary_complete.isoformat(),
            year_source="source",
            is_valid=False,
            needs_review=True,
            warning="transaction_date_outside_statement_period",
        )

    # If only the alternate interpretation parsed but it was also
    # outside the period, retain it as useful diagnostic evidence.
    if alternate_complete is not None:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=alternate_complete.isoformat(),
            year_source="source",
            is_valid=False,
            needs_review=True,
            warning="transaction_date_outside_statement_period",
        )

    # --------------------------------------------------------
    # Partial dates
    # --------------------------------------------------------

    primary_candidates = _partial_period_candidates(
        normalized_input,
        statement_start=statement_start,
        statement_end=statement_end,
        date_order=date_order,
    )

    if len(primary_candidates) == 1:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=primary_candidates[0].isoformat(),
            year_source="statement_period",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    if len(primary_candidates) > 1:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=None,
            year_source="statement_period",
            is_valid=True,
            needs_review=True,
            warning="transaction_date_ambiguous",
        )

    alternate_candidates = _partial_period_candidates(
        normalized_input,
        statement_start=statement_start,
        statement_end=statement_end,
        date_order=alternate_order,
    )

    if len(alternate_candidates) == 1:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=alternate_candidates[0].isoformat(),
            year_source="statement_period",
            is_valid=True,
            needs_review=False,
            warning=None,
        )

    if len(alternate_candidates) > 1:
        return NormalizedTransactionDate(
            raw_value=raw_value,
            normalized_value=None,
            year_source="statement_period",
            is_valid=True,
            needs_review=True,
            warning="transaction_date_ambiguous",
        )

    return NormalizedTransactionDate(
        raw_value=raw_value,
        normalized_value=None,
        year_source="statement_period",
        is_valid=False,
        needs_review=True,
        warning="transaction_date_outside_statement_period",
    )