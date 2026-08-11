from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from experiments.reconciliation.consolidate_transactions import (
    consolidate_transactions,
)
from experiments.reconciliation.reconcile_statement_totals import (
    reconcile_statement_totals,
)
from experiments.transactions.normalize_transactions import (
    normalize_transaction_records,
)


TransactionRecord = dict[str, Any]
MetadataRecord = dict[str, Any]


def _metadata_value(
    metadata: MetadataRecord,
    field_name: str,
) -> Any:
    """Return the plain value stored in a metadata field."""
    value = metadata.get(field_name)

    if isinstance(value, dict):
        return value.get("value")

    return value


def _as_decimal(value: Any) -> Decimal | None:
    """Convert a JSON-compatible financial value to Decimal."""
    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _apply_statement_level_reconciliation(
    reconciliation_result: dict[str, Any],
) -> dict[str, Any]:
    """
    Approve statement-level reconciliation when the opening/closing equation
    matches exactly, even when the statement has no running-balance column.

    A statement can be mathematically reconciled using:

        opening balance + credits - debits = closing balance

    Transaction-level running-balance checks remain authoritative when they are
    available. Missing reported balances are treated as informational when no
    transaction-level balance values exist and the final statement equation
    matches exactly.
    """
    result = dict(reconciliation_result)

    opening_balance = _as_decimal(result.get("opening_balance"))
    closing_balance = _as_decimal(result.get("closing_balance"))
    calculated_closing = _as_decimal(
        result.get("calculated_closing_balance")
    )
    balance_difference = _as_decimal(result.get("balance_difference"))

    checked_balance_count = int(
        result.get("checked_balance_count") or 0
    )
    mismatched_balance_count = int(
        result.get("mismatched_balance_count") or 0
    )

    has_complete_statement_totals = (
        opening_balance is not None
        and closing_balance is not None
        and calculated_closing is not None
        and balance_difference is not None
    )

    final_equation_matches = (
        has_complete_statement_totals
        and balance_difference == Decimal("0")
        and calculated_closing == closing_balance
    )

    no_running_balances_available = checked_balance_count == 0
    no_running_balance_mismatches = mismatched_balance_count == 0

    if (
        final_equation_matches
        and no_running_balances_available
        and no_running_balance_mismatches
    ):
        result["status"] = "reconciled"
        result["is_reconciled"] = True
        result["has_balance_mismatches"] = False

        warnings = list(result.get("warnings") or [])
        result["warnings"] = [
            warning
            for warning in warnings
            if not str(warning).startswith(
                "reported_balance_missing_at_index_"
            )
        ]

    return result


def reconcile_statement(
    transactions: list[TransactionRecord],
    metadata: MetadataRecord,
    *,
    statement_year: int | None = None,
    extraction_method: str = "ocr",
    date_order: str = "MDY",
) -> dict[str, Any]:
    """
    Run the complete statement reconciliation pipeline.

    Pipeline:

        parsed transactions
        -> ledger/detail consolidation
        -> canonical transaction normalization
        -> statement totals reconciliation
        -> running-balance validation
        -> statement-level reconciliation fallback
        -> JSON-compatible result
    """
    if not isinstance(transactions, list):
        raise TypeError("transactions must be a list.")

    if not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary.")

    currency = _metadata_value(metadata, "currency")
    opening_balance = _metadata_value(metadata, "opening_balance")
    closing_balance = _metadata_value(metadata, "closing_balance")

    consolidation = consolidate_transactions(transactions)

    normalized_transactions = normalize_transaction_records(
        consolidation["transactions"],
        currency=currency,
        statement_year=statement_year,
        extraction_method=extraction_method,
        date_order=date_order,
    )

    reconciliation = reconcile_statement_totals(
        normalized_transactions,
        opening_balance=opening_balance,
        closing_balance=closing_balance,
        currency=currency,
    )

    reconciliation_result = _apply_statement_level_reconciliation(
        reconciliation.as_dict()
    )

    pipeline_warnings: list[str] = []

    for warning in consolidation["warnings"]:
        if warning not in pipeline_warnings:
            pipeline_warnings.append(warning)

    for warning in reconciliation_result.get("warnings", []):
        if warning not in pipeline_warnings:
            pipeline_warnings.append(warning)

    return {
        "consolidation": {
            "original_transaction_count": len(transactions),
            "ledger_transaction_count": consolidation[
                "ledger_transaction_count"
            ],
            "detail_transaction_count": consolidation[
                "detail_transaction_count"
            ],
            "exact_duplicate_count": consolidation[
                "exact_duplicate_count"
            ],
            "corrected_amount_count": consolidation[
                "corrected_amount_count"
            ],
            "unmatched_detail_count": consolidation[
                "unmatched_detail_count"
            ],
            "warnings": list(consolidation["warnings"]),
        },
        "transactions": [
            transaction.as_dict()
            for transaction in normalized_transactions
        ],
        "reconciliation": reconciliation_result,
        "pipeline_status": reconciliation_result["status"],
        "warnings": pipeline_warnings,
    }