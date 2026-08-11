from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evaluation_tools.evaluation_metrics import (
    EvaluationSummary,
    calculate_field_metrics,
)
from evaluation_tools.field_comparison import (
    FieldComparison,
    compare_amount,
    compare_exact,
    compare_text,
)
from evaluation_tools.result_adapter import adapt_processing_result


@dataclass(frozen=True)
class StatementEvaluation:
    document_comparisons: tuple[FieldComparison, ...]
    transaction_comparisons: tuple[FieldComparison, ...]
    document_summary: EvaluationSummary
    transaction_summary: EvaluationSummary
    expected_transaction_count: int
    actual_transaction_count: int
    transaction_count_difference: int


DOCUMENT_EXACT_FIELDS = (
    "country",
    "language",
    "currency",
    "account_type",
    "statement_start_date",
    "statement_end_date",
    "processing_status",
    "is_reconciled",
)

DOCUMENT_TEXT_FIELDS = (
    "bank_name",
    "account_holder",
    "masked_account_number",
)

DOCUMENT_AMOUNT_FIELDS = (
    "opening_balance",
    "closing_balance",
)

TRANSACTION_EXACT_FIELDS = (
    "transaction_date",
    "transaction_type",
    "currency",
    "page_number",
)

TRANSACTION_TEXT_FIELDS = (
    "description",
)

TRANSACTION_AMOUNT_FIELDS = (
    "amount",
    "debit",
    "credit",
    "balance",
)


def compare_document_fields(
    expected: dict[str, Any],
    actual: dict[str, Any],
) -> list[FieldComparison]:
    comparisons: list[FieldComparison] = []

    for field_name in DOCUMENT_EXACT_FIELDS:
        expected_value = expected.get(field_name)

        if field_name == "processing_status":
            expected_value = expected.get("expected_status")

        if field_name == "is_reconciled":
            expected_value = expected.get("expected_reconciled")

        comparisons.append(
            compare_exact(
                field_name,
                expected_value,
                actual.get(field_name),
            )
        )

    for field_name in DOCUMENT_TEXT_FIELDS:
        comparisons.append(
            compare_text(
                field_name,
                expected.get(field_name),
                actual.get(field_name),
            )
        )

    for field_name in DOCUMENT_AMOUNT_FIELDS:
        comparisons.append(
            compare_amount(
                field_name,
                expected.get(field_name),
                actual.get(field_name),
            )
        )

    return comparisons


def compare_transaction_fields(
    expected: dict[str, Any],
    actual: dict[str, Any],
    transaction_index: int,
) -> list[FieldComparison]:
    comparisons: list[FieldComparison] = []
    prefix = f"transaction_{transaction_index}"

    for field_name in TRANSACTION_EXACT_FIELDS:
        comparisons.append(
            compare_exact(
                f"{prefix}.{field_name}",
                expected.get(field_name),
                actual.get(field_name),
            )
        )

    for field_name in TRANSACTION_TEXT_FIELDS:
        comparisons.append(
            compare_text(
                f"{prefix}.{field_name}",
                expected.get(field_name),
                actual.get(field_name),
            )
        )

    for field_name in TRANSACTION_AMOUNT_FIELDS:
        comparisons.append(
            compare_amount(
                f"{prefix}.{field_name}",
                expected.get(field_name),
                actual.get(field_name),
            )
        )

    return comparisons


def evaluate_statement(
    expected: dict[str, Any],
    raw_actual: dict[str, Any],
) -> StatementEvaluation:
    actual = adapt_processing_result(raw_actual)

    document_comparisons = compare_document_fields(
        expected,
        actual,
    )

    expected_transactions = expected.get("transactions") or []
    actual_transactions = actual.get("transactions") or []

    transaction_comparisons: list[FieldComparison] = []

    comparable_count = min(
        len(expected_transactions),
        len(actual_transactions),
    )

    for position in range(comparable_count):
        expected_transaction = expected_transactions[position]
        actual_transaction = actual_transactions[position]

        transaction_index = int(
            expected_transaction.get(
                "transaction_index",
                position + 1,
            )
        )

        transaction_comparisons.extend(
            compare_transaction_fields(
                expected_transaction,
                actual_transaction,
                transaction_index,
            )
        )

    expected_count = len(expected_transactions)
    actual_count = len(actual_transactions)

    return StatementEvaluation(
        document_comparisons=tuple(document_comparisons),
        transaction_comparisons=tuple(
            transaction_comparisons
        ),
        document_summary=calculate_field_metrics(
            document_comparisons
        ),
        transaction_summary=calculate_field_metrics(
            transaction_comparisons
        ),
        expected_transaction_count=expected_count,
        actual_transaction_count=actual_count,
        transaction_count_difference=actual_count - expected_count,
    )
