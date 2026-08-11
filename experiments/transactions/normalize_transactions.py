from __future__ import annotations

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
    bounding_box = transaction.get(
        "source_bounding_box"
    )

    if not isinstance(bounding_box, dict):
        source = transaction.get("source")

        if isinstance(source, dict):
            bounding_box = source.get(
                "bounding_box"
            )

    if not isinstance(bounding_box, dict):
        bounding_box = transaction.get(
            "bounding_box"
        )

    row_confidence = transaction.get(
        "row_confidence",
        0.5,
    )

    try:
        confidence = float(row_confidence)
    except (TypeError, ValueError):
        confidence = 0.5

    return {
        "page_number": int(
            transaction.get("page_number", 0)
        ),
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
        amount_result = normalize_debit_credit_columns(
            debit_raw,
            credit_raw,
        )
    else:
        amount_result = normalize_signed_transaction_amount(
            signed_amount_raw or ""
        )

    balance_result = normalize_transaction_balance(
        balance_raw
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
        transaction_date=date_result.normalized_value,
        description=normalized_description,
        transaction_type=amount_result.transaction_type,
        amount=amount_result.amount,
        debit=amount_result.debit,
        credit=amount_result.credit,
        balance=balance_result.balance,
        currency=resolved_currency,
        source=source,
        raw_date=raw_date or None,
        raw_description=raw_description or None,
        raw_amount=amount_result.raw_value or None,
        confidence=confidence,
        status=validation.status,
        warnings=list(validation.warnings),
    )


def normalize_transaction_records(
    transactions: list[TransactionRecord],
    *,
    currency: str | None,
    statement_year: int | None = None,
    extraction_method: str = "ocr",
    date_order: str = "MDY",
) -> list[NormalizedTransaction]:
    if not isinstance(transactions, list):
        raise TypeError(
            "transactions must be a list."
        )

    normalized: list[NormalizedTransaction] = []

    for index, transaction in enumerate(
        transactions,
        start=1,
    ):
        normalized.append(
            normalize_transaction_record(
                transaction,
                transaction_index=index,
                currency=currency,
                statement_year=statement_year,
                extraction_method=extraction_method,
                date_order=date_order,
            )
        )

    return normalized