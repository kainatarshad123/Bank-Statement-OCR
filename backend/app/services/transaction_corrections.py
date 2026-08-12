"""Human transaction correction and re-reconciliation services."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import uuid4

from backend.app.schemas.corrections import (
    TransactionCorrectionRequest,
)
from experiments.reconciliation.reconcile_statement import (
    _apply_statement_level_reconciliation,
)
from experiments.reconciliation.reconcile_statement_totals import (
    reconcile_statement_totals,
)
from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
    TransactionSource,
)
from experiments.pipeline.process_statement import (
    determine_processing_status,
)
from experiments.transactions.normalize_transaction_amounts import (
    normalize_debit_credit_columns,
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
from experiments.transactions.validate_transaction import (
    validate_normalized_transaction,
)

EDITABLE_TRANSACTION_FIELDS = (
    "transaction_date",
    "description",
    "debit",
    "credit",
    "balance",
)

MONEY_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def _metadata_value(
    metadata: dict[str, Any],
    field_name: str,
) -> Any:
    """Return the plain value contained in a metadata field."""

    value = metadata.get(field_name)

    if isinstance(value, dict):
        return value.get("value")

    return value


def _decimal_value(
    value: Any,
    *,
    field_name: str,
    allow_negative: bool = True,
) -> Decimal | None:
    """Convert a stored or corrected financial value to Decimal."""

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        raise ValueError(
            f"{field_name} cannot be empty."
        )

    try:
        decimal_value = Decimal(text).quantize(
            MONEY_PLACES
        )
    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ) as exc:
        raise ValueError(
            f"{field_name} must be a valid decimal value."
        ) from exc

    if not allow_negative and decimal_value < ZERO:
        raise ValueError(
            f"{field_name} cannot be negative."
        )

    return decimal_value


def _money_string(
    value: Decimal | None,
) -> str | None:
    """Return a canonical JSON-compatible money string."""

    if value is None:
        return None

    return format(value, "f")


def _validate_transaction_date(
    value: str | None,
) -> str | None:
    """Validate canonical ISO transaction dates."""

    if value is None:
        return None

    cleaned = value.strip()

    if not cleaned:
        raise ValueError(
            "transaction_date cannot be empty."
        )

    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(
            "transaction_date must use YYYY-MM-DD format."
        ) from exc

    return parsed.isoformat()


def _build_transaction_source(
    transaction: dict[str, Any],
) -> TransactionSource:
    """Rebuild immutable source evidence from stored canonical data."""

    source_data = transaction.get("source")

    if not isinstance(source_data, dict):
        raise ValueError(
            "Stored transaction source evidence is missing."
        )

    bounding_box = source_data.get(
        "bounding_box"
    )

    if not isinstance(bounding_box, dict):
        raise ValueError(
            "Stored transaction bounding box is missing."
        )

    return TransactionSource(
        page_number=int(
            source_data.get("page_number", 0)
        ),
        bounding_box=dict(bounding_box),
        extraction_method=str(
            source_data.get(
                "extraction_method",
                "unknown",
            )
        ),
        source_text=str(
            source_data.get(
                "source_text",
                "",
            )
        ),
        confidence=float(
            source_data.get(
                "confidence",
                0.0,
            )
        ),
    )


def _normalized_transaction_from_dict(
    transaction: dict[str, Any],
) -> NormalizedTransaction:
    """Rebuild one canonical transaction without re-running OCR normalization."""

    source = _build_transaction_source(
        transaction
    )

    debit = _decimal_value(
        transaction.get("debit"),
        field_name="debit",
        allow_negative=False,
    )

    credit = _decimal_value(
        transaction.get("credit"),
        field_name="credit",
        allow_negative=False,
    )

    balance = _decimal_value(
        transaction.get("balance"),
        field_name="balance",
    )

    amount = _decimal_value(
        transaction.get("amount"),
        field_name="amount",
        allow_negative=False,
    )

    return NormalizedTransaction(
        transaction_index=int(
            transaction["transaction_index"]
        ),
        transaction_date=(
            str(transaction["transaction_date"])
            if transaction.get(
                "transaction_date"
            )
            is not None
            else None
        ),
        description=str(
            transaction.get(
                "description",
                "[DESCRIPTION UNAVAILABLE]",
            )
        ),
        transaction_type=str(
            transaction.get(
                "transaction_type",
                "unknown",
            )
        ),
        amount=amount,
        debit=debit,
        credit=credit,
        balance=balance,
        currency=(
            str(transaction["currency"])
            if transaction.get("currency")
            is not None
            else None
        ),
        source=source,
        raw_date=(
            str(transaction["raw_date"])
            if transaction.get("raw_date")
            is not None
            else None
        ),
        raw_description=(
            str(transaction["raw_description"])
            if transaction.get(
                "raw_description"
            )
            is not None
            else None
        ),
        raw_amount=(
            str(transaction["raw_amount"])
            if transaction.get(
                "raw_amount"
            )
            is not None
            else None
        ),
        confidence=float(
            transaction.get(
                "confidence",
                0.0,
            )
        ),
        status=str(
            transaction.get(
                "status",
                "review_required",
            )
        ),
        warnings=[
            str(warning)
            for warning in (
                transaction.get("warnings")
                or []
            )
        ],
    )


def _apply_editable_fields(
    transaction: dict[str, Any],
    correction: TransactionCorrectionRequest,
) -> tuple[
    dict[str, Any],
    list[str],
    dict[str, dict[str, Any]],
]:
    """Apply permitted human edits while preserving source evidence."""

    corrected = deepcopy(transaction)

    supplied_fields = (
        correction.model_fields_set
        & set(EDITABLE_TRANSACTION_FIELDS)
    )

    corrected_fields: list[str] = []
    changes: dict[
        str,
        dict[str, Any],
    ] = {}

    if "transaction_date" in supplied_fields:
        corrected["transaction_date"] = (
            _validate_transaction_date(
                correction.transaction_date
            )
        )

    if "description" in supplied_fields:
        if correction.description is None:
            raise ValueError(
                "description cannot be null."
            )

        corrected["description"] = (
            correction.description.strip()
        )

    if "debit" in supplied_fields:
        debit = _decimal_value(
            correction.debit,
            field_name="debit",
            allow_negative=False,
        )

        corrected["debit"] = _money_string(
            debit
        )

        if debit is not None:
            corrected["credit"] = None

    if "credit" in supplied_fields:
        credit = _decimal_value(
            correction.credit,
            field_name="credit",
            allow_negative=False,
        )

        corrected["credit"] = _money_string(
            credit
        )

        if credit is not None:
            corrected["debit"] = None

    if "balance" in supplied_fields:
        balance = _decimal_value(
            correction.balance,
            field_name="balance",
        )

        corrected["balance"] = _money_string(
            balance
        )

    debit = _decimal_value(
        corrected.get("debit"),
        field_name="debit",
        allow_negative=False,
    )

    credit = _decimal_value(
        corrected.get("credit"),
        field_name="credit",
        allow_negative=False,
    )

    if debit is not None and credit is not None:
        raise ValueError(
            "A transaction cannot contain both debit and credit."
        )

    if debit is not None:
        corrected["transaction_type"] = (
            "debit"
        )
        corrected["amount"] = _money_string(
            debit
        )
    elif credit is not None:
        corrected["transaction_type"] = (
            "credit"
        )
        corrected["amount"] = _money_string(
            credit
        )
    else:
        corrected["transaction_type"] = (
            "unknown"
        )
        corrected["amount"] = None

    for field_name in EDITABLE_TRANSACTION_FIELDS:
        if field_name not in supplied_fields:
            continue

        old_value = transaction.get(
            field_name
        )
        new_value = corrected.get(
            field_name
        )

        if old_value == new_value:
            continue

        corrected_fields.append(
            field_name
        )

        changes[field_name] = {
            "original_value": old_value,
            "corrected_value": new_value,
        }

    if not corrected_fields:
        raise ValueError(
            "The correction does not change any transaction value."
        )

    return (
        corrected,
        corrected_fields,
        changes,
    )

def _revalidate_corrected_transaction(
    transaction: dict[str, Any],
) -> dict[str, Any]:
    """
    Revalidate canonical transaction fields after a human correction.

    Original source evidence and raw extraction fields are preserved.
    """

    corrected = deepcopy(transaction)

    transaction_date = corrected.get(
        "transaction_date"
    )

    date_result = normalize_transaction_date(
        (
            str(transaction_date)
            if transaction_date is not None
            else ""
        )
    )

    description_result = (
        normalize_transaction_description(
            str(
                corrected.get(
                    "description",
                    "",
                )
            ),
            remove_leading_date=False,
            remove_trailing_amounts=False,
        )
    )

    debit = corrected.get("debit")
    credit = corrected.get("credit")

    amount_result = (
        normalize_debit_credit_columns(
            (
                str(debit)
                if debit is not None
                else None
            ),
            (
                str(credit)
                if credit is not None
                else None
            ),
        )
    )

    balance = corrected.get("balance")

    balance_result = (
        normalize_transaction_balance(
            (
                str(balance)
                if balance is not None
                else None
            )
        )
    )

    currency = corrected.get("currency")

    source = corrected.get("source")

    if not isinstance(source, dict):
        raise ValueError(
            "Stored transaction source evidence is missing."
        )

    try:
        source_confidence = float(
            source.get(
                "confidence",
                0.0,
            )
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Stored transaction source confidence is invalid."
        ) from exc

    validation = validate_normalized_transaction(
        date_result=date_result,
        description_result=description_result,
        amount_result=amount_result,
        balance_result=balance_result,
        currency=(
            str(currency)
            if currency is not None
            else None
        ),
        source_confidence=source_confidence,
    )

    corrected["status"] = validation.status
    corrected["warnings"] = list(
        validation.warnings
    )

    return corrected

def _merge_reconciliation_warnings(
    existing_warnings: list[Any],
    previous_reconciliation: dict[str, Any],
    new_reconciliation: dict[str, Any],
) -> list[str]:
    """Replace stale reconciliation warnings while preserving others."""

    previous_reconciliation_warnings = {
        str(warning)
        for warning in (
            previous_reconciliation.get(
                "warnings"
            )
            or []
        )
    }

    merged: list[str] = []

    for warning in existing_warnings:
        warning_text = str(warning)

        if (
            warning_text
            in previous_reconciliation_warnings
        ):
            continue

        if warning_text not in merged:
            merged.append(
                warning_text
            )

    for warning in (
        new_reconciliation.get("warnings")
        or []
    ):
        warning_text = str(warning)

        if warning_text not in merged:
            merged.append(
                warning_text
            )

    return merged


def apply_transaction_correction(
    *,
    statement_id: str,
    stored_response: dict[str, Any],
    transaction_index: int,
    correction: TransactionCorrectionRequest,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    list[str],
]:
    """
    Apply one human correction and rerun canonical reconciliation.

    The function intentionally operates after extraction and normalization.
    Original OCR/native source evidence and raw fields are never rewritten.
    """

    if transaction_index < 1:
        raise ValueError(
            "transaction_index must be at least 1."
        )

    updated_response = deepcopy(
        stored_response
    )

    statement_result = updated_response.get(
        "result"
    )

    if not isinstance(
        statement_result,
        dict,
    ):
        raise LookupError(
            "Processed statement result is unavailable."
        )

    transactions = statement_result.get(
        "transactions"
    )

    if not isinstance(
        transactions,
        list,
    ):
        raise LookupError(
            "Stored statement transactions are unavailable."
        )

    transaction_position: int | None = None

    for position, transaction in enumerate(
        transactions
    ):
        if not isinstance(
            transaction,
            dict,
        ):
            continue

        if (
            transaction.get(
                "transaction_index"
            )
            == transaction_index
        ):
            transaction_position = position
            break

    if transaction_position is None:
        raise LookupError(
            "Transaction was not found."
        )

    original_transaction = transactions[
        transaction_position
    ]

    (
        corrected_transaction,
        corrected_fields,
        changes,
    ) = _apply_editable_fields(
        original_transaction,
        correction,
    )

    corrected_transaction = (
    _revalidate_corrected_transaction(
        corrected_transaction
    )
)

    transactions[
        transaction_position
    ] = corrected_transaction

    normalized_transactions = [
        _normalized_transaction_from_dict(
            transaction
        )
        for transaction in transactions
        if isinstance(transaction, dict)
    ]

    if len(normalized_transactions) != len(
        transactions
    ):
        raise ValueError(
            "Stored transaction data has an invalid structure."
        )

    metadata = statement_result.get(
        "metadata"
    )

    if not isinstance(metadata, dict):
        raise LookupError(
            "Stored statement metadata is unavailable."
        )

    opening_balance = _metadata_value(
        metadata,
        "opening_balance",
    )

    closing_balance = _metadata_value(
        metadata,
        "closing_balance",
    )

    currency = _metadata_value(
        metadata,
        "currency",
    )

    previous_reconciliation = (
        statement_result.get(
            "reconciliation"
        )
    )

    if not isinstance(
        previous_reconciliation,
        dict,
    ):
        previous_reconciliation = {}

    reconciliation = (
        reconcile_statement_totals(
            normalized_transactions,
            opening_balance=opening_balance,
            closing_balance=closing_balance,
            currency=(
                str(currency)
                if currency is not None
                else None
            ),
        )
    )

    reconciliation_data = (
        _apply_statement_level_reconciliation(
            reconciliation.as_dict()
        )
    )

    existing_warnings = (
        statement_result.get(
            "warnings"
        )
        or []
    )

    statement_result["warnings"] = (
        _merge_reconciliation_warnings(
            existing_warnings,
            previous_reconciliation,
            reconciliation_data,
        )
    )

    is_reconciled = (
        reconciliation_data.get("status")
        == "reconciled"
    )

    processing_status = determine_processing_status(
    metadata,
    {
        "reconciliation": reconciliation_data,
    },
    statement_result["warnings"],
)

    statement_result[
        "transactions"
    ] = transactions

    statement_result[
        "transaction_count"
    ] = len(transactions)

    statement_result[
        "reconciliation"
    ] = reconciliation_data

    statement_result[
        "is_reconciled"
    ] = is_reconciled

    statement_result[
        "processing_status"
    ] = processing_status

    statement_result[
        "requires_review"
    ] = processing_status == "review_required"

    correction_history = statement_result.get(
        "correction_history"
    )

    if not isinstance(
        correction_history,
        list,
    ):
        correction_history = []

    correction_history.append(
        {
            "correction_id": str(
                uuid4()
            ),
            "transaction_index": (
                transaction_index
            ),
            "corrected_fields": list(
                corrected_fields
            ),
            "changes": changes,
            "reason": (
                correction.reason.strip()
                if correction.reason
                and correction.reason.strip()
                else None
            ),
            "corrected_at": (
                datetime.now(UTC).isoformat()
            ),
        }
    )

    statement_result[
        "correction_history"
    ] = correction_history

    updated_response[
        "processing_status"
    ] = processing_status

    updated_response["succeeded"] = True

    updated_response["warnings"] = list(
        statement_result["warnings"]
    )

    return (
        updated_response,
        corrected_transaction,
        corrected_fields,
    )