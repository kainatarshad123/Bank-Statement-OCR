from __future__ import annotations

import re

from datetime import date
from typing import Any

from experiments.transactions.build_transaction_source import (
    build_transaction_source,
)
from experiments.transactions.normalize_transaction_amounts import (
    normalize_debit_credit_columns,
    normalize_signed_transaction_amount,
)
from experiments.transactions.normalize_transaction_balances import (
    normalize_transaction_balance,
)
from experiments.transactions.normalize_transaction_dates import (
    normalize_transaction_date,
    normalize_transaction_period_date,
)
from experiments.transactions.normalize_transaction_descriptions import (
    normalize_transaction_description,
)
from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
)
from experiments.transactions.validate_transaction import (
    calculate_transaction_confidence,
    validate_normalized_transaction,
)


TransactionRecord = dict[str, Any]


def _first_available(
    transaction: TransactionRecord,
    *keys: str,
) -> Any:
    for key in keys:
        value = transaction.get(key)

        if value is not None and str(value).strip():
            return value

    return None


def _text_value(
    value: Any,
) -> str | None:
    if value is None:
        return None

    cleaned = str(value).strip()

    return cleaned or None


def _build_source_text(
    transaction: TransactionRecord,
) -> str:
    date_value = _text_value(
        _first_available(
            transaction,
            "transaction_date",
            "date",
            "raw_date",
        )
    )

    description = _text_value(
        _first_available(
            transaction,
            "raw_description",
            "cleaned_description",
            "description",
        )
    )

    debit = _text_value(
        _first_available(
            transaction,
            "raw_debit",
            "debit",
        )
    )

    credit = _text_value(
        _first_available(
            transaction,
            "raw_credit",
            "credit",
        )
    )

    balance = _text_value(
        _first_available(
            transaction,
            "raw_balance",
            "running_balance",
            "balance",
        )
    )

    parts = [
        value
        for value in (
            date_value,
            description,
            debit,
            credit,
            balance,
        )
        if value
    ]

    return " ".join(parts)


def _build_source_line(
    transaction: TransactionRecord,
) -> dict[str, Any]:
    source = transaction.get("source")

    if not isinstance(source, dict):
        source = {}

    bounding_box = transaction.get(
        "source_bounding_box"
    )

    if not isinstance(bounding_box, dict):
        bounding_box = source.get(
            "bounding_box"
        )

    if not isinstance(bounding_box, dict):
        bounding_box = transaction.get(
            "bounding_box"
        )

    page_value = transaction.get(
        "page_number"
    )

    if page_value is None:
        page_value = source.get(
            "page_number",
            0,
        )

    try:
        page_number = int(page_value)
    except (TypeError, ValueError):
        page_number = 0

    # Prefer an explicit transaction row confidence. When fallback
    # source grounding has supplied stronger source evidence, preserve
    # that confidence instead of silently reverting to the legacy 0.5
    # default during normalization.
    row_confidence = transaction.get(
        "row_confidence"
    )

    if row_confidence is None:
        for confidence_key in (
            "confidence",
            "ocr_confidence",
            "row_confidence",
        ):
            candidate = source.get(
                confidence_key
            )

            if candidate is not None:
                row_confidence = candidate
                break

    try:
        confidence = float(row_confidence)
    except (TypeError, ValueError):
        confidence = 0.5

    confidence = max(
        0.0,
        min(confidence, 1.0),
    )

    return {
        "page_number": page_number,
        "text": _build_source_text(transaction),
        "bounding_box": bounding_box,
        "ocr_confidence": confidence,
        "words": [],
    }


def normalize_transaction_record(
    transaction: TransactionRecord,
    *,
    transaction_index: int,
    currency: str | None,
    statement_year: int | None = None,
    statement_start: date | None = None,
    statement_end: date | None = None,
    extraction_method: str = "ocr",
    date_order: str = "MDY",
) -> NormalizedTransaction:
    if not isinstance(transaction, dict):
        raise TypeError(
            "Transaction record must be a dictionary."
        )

    raw_date = str(
        _first_available(
            transaction,
            "transaction_date",
            "date",
            "raw_date",
        )
        or ""
    )

    raw_description = str(
        _first_available(
            transaction,
            "raw_description",
            "cleaned_description",
            "description",
            "details",
        )
        or ""
    )

    debit_raw = _text_value(
        _first_available(
            transaction,
            "raw_debit",
            "debit",
            "withdrawal",
        )
    )

    credit_raw = _text_value(
        _first_available(
            transaction,
            "raw_credit",
            "credit",
            "deposit",
        )
    )

    signed_amount_raw = _text_value(
        _first_available(
            transaction,
            "raw_amount",
            "signed_amount",
            "amount",
            "transaction_amount",
        )
    )

    balance_raw = _text_value(
        _first_available(
            transaction,
            "raw_balance",
            "running_balance",
            "balance",
        )
    )

    resolved_currency = (
        currency
        or _text_value(
            transaction.get("currency")
        )
    )

    # --------------------------------------------------------
    # Date normalization
    # --------------------------------------------------------
    #
    # When the statement period is available, use it as
    # additional evidence for resolving ambiguous MDY/DMY
    # transaction dates.
    #
    # Example:
    #
    # Statement period:
    #     2026-07-01 -> 2026-07-31
    #
    # Raw transaction:
    #     04.07.2026
    #
    # MDY interpretation:
    #     2026-04-07 -> outside statement period
    #
    # DMY interpretation:
    #     2026-07-04 -> inside statement period
    #
    # Therefore the period-aware result is 2026-07-04.
    #

    if (
        statement_start is not None
        and statement_end is not None
    ):
        date_result = (
            normalize_transaction_period_date(
                raw_date,
                statement_start=statement_start,
                statement_end=statement_end,
                date_order=date_order,
            )
        )
    else:
        date_result = normalize_transaction_date(
            raw_date,
            statement_year=statement_year,
            date_order=date_order,
        )

    description_result = (
        normalize_transaction_description(
            raw_description,
            remove_leading_date=True,
            remove_trailing_amounts=True,
        )
    )

    if debit_raw or credit_raw:
        amount_result = (
            normalize_debit_credit_columns(
                debit_raw,
                credit_raw,
            )
        )
    else:
        amount_result = (
            normalize_signed_transaction_amount(
                signed_amount_raw or ""
            )
        )

    balance_result = (
        normalize_transaction_balance(
            balance_raw
        )
    )

    source = build_transaction_source(
        _build_source_line(transaction),
        extraction_method=extraction_method,
    )

    validation = validate_normalized_transaction(
        date_result=date_result,
        description_result=description_result,
        amount_result=amount_result,
        balance_result=balance_result,
        currency=resolved_currency,
        source_confidence=source.confidence,
    )

    confidence = calculate_transaction_confidence(
        source_confidence=source.confidence,
        date_confidence=(
            1.0
            if date_result.is_valid
            and not date_result.needs_review
            else 0.70
            if date_result.is_valid
            else 0.0
        ),
        description_confidence=(
            1.0
            if description_result.is_valid
            and not description_result.needs_review
            else 0.70
            if description_result.is_valid
            else 0.0
        ),
        amount_confidence=(
            1.0
            if amount_result.is_valid
            and not amount_result.needs_review
            else 0.70
            if amount_result.is_valid
            else 0.0
        ),
        balance_confidence=(
            1.0
            if balance_result.is_valid
            and not balance_result.needs_review
            else 0.70
            if balance_result.balance is not None
            else None
        ),
    )

    normalized_description = (
        description_result.normalized_value
        or "[DESCRIPTION UNAVAILABLE]"
    )

    return NormalizedTransaction(
        transaction_index=transaction_index,
        transaction_date=(
            date_result.normalized_value
        ),
        description=normalized_description,
        transaction_type=(
            amount_result.transaction_type
        ),
        amount=amount_result.amount,
        debit=amount_result.debit,
        credit=amount_result.credit,
        balance=balance_result.balance,
        currency=resolved_currency,
        source=source,
        raw_date=raw_date or None,
        raw_description=(
            raw_description or None
        ),
        raw_amount=(
            amount_result.raw_value or None
        ),
        confidence=confidence,
        status=validation.status,
        warnings=list(validation.warnings),
    )



def _infer_transaction_date_order(
    transactions: list[TransactionRecord],
    *,
    default: str,
) -> str:
    """
    Infer numeric MDY/DMY ordering from unambiguous transaction
    dates across the document.

    Examples:

        13/10/2022 -> DMY evidence
        10/13/2022 -> MDY evidence

        05/10/2002 -> ambiguous, contributes no evidence

    A single consistent evidence family may override the configured
    default. Conflicting or absent evidence retains the default.

    This deliberately does not use country, language, bank name,
    statement template, or statement-period proximity.
    """

    if default not in {"MDY", "DMY"}:
        raise ValueError(
            "default must be 'MDY' or 'DMY'."
        )

    numeric_date_pattern = re.compile(
        r"^\s*"
        r"(?P<first>\d{1,2})"
        r"[./-]"
        r"(?P<second>\d{1,2})"
        r"(?:[./-]\d{2,4})?"
        r"\b"
    )

    evidence: set[str] = set()

    for transaction in transactions:
        if not isinstance(transaction, dict):
            continue

        raw_value = _first_available(
            transaction,
            "transaction_date",
            "date",
            "raw_date",
        )

        if raw_value is None:
            continue

        match = numeric_date_pattern.match(
            str(raw_value).strip()
        )

        if not match:
            continue

        first = int(match.group("first"))
        second = int(match.group("second"))

        # DMY evidence:
        # day cannot be a month, while month is valid.
        if (
            13 <= first <= 31
            and 1 <= second <= 12
        ):
            evidence.add("DMY")

        # MDY evidence:
        # day cannot be a month, while month is valid.
        elif (
            1 <= first <= 12
            and 13 <= second <= 31
        ):
            evidence.add("MDY")

    if evidence == {"DMY"}:
        return "DMY"

    if evidence == {"MDY"}:
        return "MDY"

    return default

def _is_non_transaction_balance_marker(
    transaction: TransactionRecord,
) -> bool:
    """
    Return True for ledger-boundary rows that carry only a balance.

    Opening/closing balance markers describe statement state rather than
    monetary activity. They must not be emitted as transactions when they
    contain no debit, credit, or transaction amount.
    """

    if not isinstance(transaction, dict):
        return False

    debit = _text_value(
        _first_available(
            transaction,
            "raw_debit",
            "debit",
            "withdrawal",
        )
    )

    credit = _text_value(
        _first_available(
            transaction,
            "raw_credit",
            "credit",
            "deposit",
        )
    )

    amount = _text_value(
        _first_available(
            transaction,
            "raw_amount",
            "signed_amount",
            "amount",
            "transaction_amount",
        )
    )

    balance = _text_value(
        _first_available(
            transaction,
            "raw_balance",
            "running_balance",
            "balance",
        )
    )

    # A real monetary row must never be removed merely because its
    # description contains words such as "opening balance".
    if debit or credit or amount or not balance:
        return False

    description = _text_value(
        _first_available(
            transaction,
            "raw_description",
            "cleaned_description",
            "description",
            "details",
        )
    )

    if not description:
        return False

    normalized_description = re.sub(
        r"[^a-z0-9]+",
        " ",
        description.casefold(),
    ).strip()

    balance_markers = (
        "opening balance",
        "starting balance",
        "balance brought forward",
        "brought forward balance",
        "balance b f",
        "balance bf",
        "closing balance",
        "ending balance",
        "balance carried forward",
        "carried forward balance",
        "balance c f",
        "balance cf",
    )

    return any(
        marker in normalized_description
        for marker in balance_markers
    )

def normalize_transaction_records(
    transactions: list[TransactionRecord],
    *,
    currency: str | None,
    statement_year: int | None = None,
    statement_start: date | None = None,
    statement_end: date | None = None,
    extraction_method: str = "ocr",
    date_order: str = "MDY",
) -> list[NormalizedTransaction]:
    if not isinstance(transactions, list):
        raise TypeError(
            "transactions must be a list."
        )

    transaction_rows = [
        transaction
        for transaction in transactions
        if not _is_non_transaction_balance_marker(
            transaction
        )
    ]

    effective_date_order = _infer_transaction_date_order(
        transaction_rows,
        default=date_order,
    )

    normalized: list[NormalizedTransaction] = []

    for index, transaction in enumerate(
        transaction_rows,
        start=1,
    ):
        normalized.append(
            normalize_transaction_record(
                transaction,
                transaction_index=index,
                currency=currency,
                statement_year=statement_year,
                statement_start=statement_start,
                statement_end=statement_end,
                extraction_method=extraction_method,
                date_order=effective_date_order,
            )
        )

    return normalized