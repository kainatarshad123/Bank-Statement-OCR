from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final


MONTH_NAME_FORMATS: Final[tuple[str, ...]] = (
    "%B %d, %Y",
    "%B %d %Y",
    "%b %d, %Y",
    "%b %d %Y",
)

MDY_NUMERIC_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%m/%d/%Y",
    "%m-%d-%Y",
    "%m.%d.%Y",
    "%m/%d/%y",
    "%m-%d-%y",
    "%m.%d.%y",
)

DMY_NUMERIC_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d.%m.%y",
)

ISO_DATE_FORMATS: Final[tuple[str, ...]] = (
    "%Y-%m-%d",
)


PARTIAL_MONTH_NAME_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(?P<month>[A-Za-z]+)\s+(?P<day>\d{1,2})$"
)


@dataclass(frozen=True)
class NormalizedStatementDate:
    raw_value: str
    iso_value: str | None
    year: int | None
    month: int | None
    day: int | None
    is_complete: bool
    needs_review: bool
    warning: str | None = None

    def as_dict(self) -> dict[str, str | int | bool | None]:
        return {
            "raw_value": self.raw_value,
            "iso_value": self.iso_value,
            "year": self.year,
            "month": self.month,
            "day": self.day,
            "is_complete": self.is_complete,
            "needs_review": self.needs_review,
            "warning": self.warning,
        }


def _normalize_spaces(value: str) -> str:
    return " ".join(value.strip().split())


def _parse_complete_date(
    value: str,
    *,
    date_order: str,
) -> date | None:
    numeric_formats = (
        DMY_NUMERIC_DATE_FORMATS
        if date_order == "DMY"
        else MDY_NUMERIC_DATE_FORMATS
    )

    for date_format in MONTH_NAME_FORMATS + ISO_DATE_FORMATS + numeric_formats:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    return None


def _parse_partial_month_name(
    value: str,
) -> tuple[int, int] | None:
    match = PARTIAL_MONTH_NAME_PATTERN.fullmatch(value)

    if not match:
        return None

    month_text = match.group("month")
    day = int(match.group("day"))

    month: int | None = None

    for month_format in ("%B", "%b"):
        try:
            month = datetime.strptime(
                month_text,
                month_format,
            ).month
            break
        except ValueError:
            continue

    if month is None:
        return None

    try:
        date(2000, month, day)
    except ValueError:
        return None

    return month, day


def normalize_statement_date(
    raw_value: str,
    *,
    inferred_year: int | None = None,
    date_order: str = "MDY",
) -> NormalizedStatementDate:
    """
    Normalize one extracted statement date.

    A year is applied only when explicitly supplied by a trusted caller.
    This function never invents a missing year.
    """

    if date_order not in {"MDY", "DMY"}:
        raise ValueError("date_order must be 'MDY' or 'DMY'.")

    normalized = _normalize_spaces(raw_value)

    if not normalized:
        return NormalizedStatementDate(
            raw_value=raw_value,
            iso_value=None,
            year=None,
            month=None,
            day=None,
            is_complete=False,
            needs_review=True,
            warning="statement_date_empty",
        )

    complete_date = _parse_complete_date(
        normalized,
        date_order=date_order,
    )

    if complete_date is not None:
        return NormalizedStatementDate(
            raw_value=raw_value,
            iso_value=complete_date.isoformat(),
            year=complete_date.year,
            month=complete_date.month,
            day=complete_date.day,
            is_complete=True,
            needs_review=False,
            warning=None,
        )

    partial_date = _parse_partial_month_name(normalized)

    if partial_date is None:
        return NormalizedStatementDate(
            raw_value=raw_value,
            iso_value=None,
            year=None,
            month=None,
            day=None,
            is_complete=False,
            needs_review=True,
            warning="statement_date_unrecognized",
        )

    month, day = partial_date

    if inferred_year is None:
        return NormalizedStatementDate(
            raw_value=raw_value,
            iso_value=None,
            year=None,
            month=month,
            day=day,
            is_complete=False,
            needs_review=True,
            warning="statement_date_year_missing",
        )

    try:
        resolved_date = date(inferred_year, month, day)
    except ValueError:
        return NormalizedStatementDate(
            raw_value=raw_value,
            iso_value=None,
            year=inferred_year,
            month=month,
            day=day,
            is_complete=False,
            needs_review=True,
            warning="statement_date_invalid",
        )

    return NormalizedStatementDate(
        raw_value=raw_value,
        iso_value=resolved_date.isoformat(),
        year=resolved_date.year,
        month=resolved_date.month,
        day=resolved_date.day,
        is_complete=True,
        needs_review=False,
        warning=None,
    )


def normalize_statement_period(
    start_raw: str,
    end_raw: str,
    *,
    inferred_end_year: int | None = None,
    date_order: str = "MDY",
) -> tuple[NormalizedStatementDate, NormalizedStatementDate, list[str]]:
    """
    Normalize a statement period.

    When an explicit end year is supplied, the start year is inferred from
    the month order. This supports periods that cross New Year:

    December 15 -> January 14, end year 2026
    becomes:
    2025-12-15 -> 2026-01-14
    """

    warnings: list[str] = []

    start_without_year = normalize_statement_date(
        start_raw,
        date_order=date_order,
    )
    end_without_year = normalize_statement_date(
        end_raw,
        date_order=date_order,
    )

    if (
        start_without_year.is_complete
        and end_without_year.is_complete
    ):
        start_date = date.fromisoformat(
            start_without_year.iso_value or ""
        )
        end_date = date.fromisoformat(
            end_without_year.iso_value or ""
        )

        if start_date > end_date:
            warnings.append(
                "statement_start_date_after_end_date"
            )

        return (
            start_without_year,
            end_without_year,
            warnings,
        )

    if inferred_end_year is None:
        for normalized_date in (
            start_without_year,
            end_without_year,
        ):
            if normalized_date.warning:
                warnings.append(normalized_date.warning)

        return (
            start_without_year,
            end_without_year,
            list(dict.fromkeys(warnings)),
        )

    start_month = start_without_year.month
    end_month = end_without_year.month

    start_year = inferred_end_year

    if (
        start_month is not None
        and end_month is not None
        and start_month > end_month
    ):
        start_year = inferred_end_year - 1

    normalized_start = normalize_statement_date(
        start_raw,
        inferred_year=start_year,
        date_order=date_order,
    )
    normalized_end = normalize_statement_date(
        end_raw,
        inferred_year=inferred_end_year,
        date_order=date_order,
    )

    for normalized_date in (
        normalized_start,
        normalized_end,
    ):
        if normalized_date.warning:
            warnings.append(normalized_date.warning)

    if (
        normalized_start.iso_value is not None
        and normalized_end.iso_value is not None
        and normalized_start.iso_value
        > normalized_end.iso_value
    ):
        warnings.append(
            "statement_start_date_after_end_date"
        )

    return (
        normalized_start,
        normalized_end,
        list(dict.fromkeys(warnings)),
    )