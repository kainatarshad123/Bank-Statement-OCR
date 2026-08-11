from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from experiments.reconciliation.consolidate_transactions import (
    consolidate_transactions,
)
from experiments.reconciliation.reconcile_statement_totals import (
    reconcile_statement_totals,
)
from experiments.transactions.normalize_transactions import (
    normalize_transaction_records,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GENERATED_RESULTS_DIR = (
    PROJECT_ROOT
    / "development_artifacts"
    / "generated_results"
)

OCR_RESULT_PATH = (
    GENERATED_RESULTS_DIR
    / "ocr_pipeline_result.json"
)

METADATA_RESULT_PATH = (
    GENERATED_RESULTS_DIR
    / "statement_metadata_result.json"
)

@pytest.fixture(scope="module")
def real_reconciliation() -> dict[str, Any]:
    ocr_payload = json.loads(
        OCR_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )

    metadata = json.loads(
        METADATA_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )

    parsed_transactions = ocr_payload[
        "parser_result"
    ]["transactions"]

    consolidation = consolidate_transactions(
        parsed_transactions
    )

    normalized_transactions = (
        normalize_transaction_records(
            consolidation["transactions"],
            currency=metadata["currency"]["value"],
            statement_year=None,
            extraction_method="ocr",
        )
    )

    reconciliation = reconcile_statement_totals(
        normalized_transactions,
        opening_balance=metadata[
            "opening_balance"
        ]["value"],
        closing_balance=metadata[
            "closing_balance"
        ]["value"],
        currency=metadata["currency"]["value"],
    )

    return {
        "parsed_transactions": parsed_transactions,
        "consolidation": consolidation,
        "normalized_transactions": normalized_transactions,
        "reconciliation": reconciliation,
    }


def test_real_parser_contains_33_rows(
    real_reconciliation: dict[str, Any],
) -> None:
    assert len(
        real_reconciliation[
            "parsed_transactions"
        ]
    ) == 33


def test_real_statement_consolidates_to_21_ledger_rows(
    real_reconciliation: dict[str, Any],
) -> None:
    consolidation = real_reconciliation[
        "consolidation"
    ]

    assert consolidation[
        "ledger_transaction_count"
    ] == 21

    assert consolidation[
        "detail_transaction_count"
    ] == 12

    assert len(
        consolidation["transactions"]
    ) == 21


def test_real_duplicate_counts_are_stable(
    real_reconciliation: dict[str, Any],
) -> None:
    consolidation = real_reconciliation[
        "consolidation"
    ]

    assert consolidation[
        "exact_duplicate_count"
    ] == 7

    assert consolidation[
        "corrected_amount_count"
    ] == 1

    assert consolidation[
        "unmatched_detail_count"
    ] == 4


def test_real_interest_credit_is_corrected(
    real_reconciliation: dict[str, Any],
) -> None:
    transactions = real_reconciliation[
        "consolidation"
    ]["transactions"]

    interest_transactions = [
        transaction
        for transaction in transactions
        if transaction.get(
            "transaction_date"
        ) == "11/09"
        and "INTEREST CREDIT"
        in str(
            transaction.get(
                "raw_description",
                "",
            )
        ).upper()
    ]

    assert len(interest_transactions) == 1

    interest = interest_transactions[0]

    assert interest["credit"] == "0.26"

    assert (
        interest[
            "amount_correction_applied"
        ]
        is True
    )


def test_real_statement_totals_are_correct(
    real_reconciliation: dict[str, Any],
) -> None:
    reconciliation = real_reconciliation[
        "reconciliation"
    ]

    assert reconciliation.total_debits == Decimal(
        "1359.53"
    )

    assert reconciliation.total_credits == Decimal(
        "1876.28"
    )


def test_real_closing_balance_reconciles(
    real_reconciliation: dict[str, Any],
) -> None:
    reconciliation = real_reconciliation[
        "reconciliation"
    ]

    assert reconciliation.opening_balance == Decimal(
        "69.96"
    )

    assert reconciliation.closing_balance == Decimal(
        "586.71"
    )

    assert (
        reconciliation.calculated_closing_balance
        == Decimal("586.71")
    )

    assert reconciliation.balance_difference == Decimal(
        "0.00"
    )


def test_all_real_running_balances_match(
    real_reconciliation: dict[str, Any],
) -> None:
    reconciliation = real_reconciliation[
        "reconciliation"
    ]

    assert reconciliation.checked_balance_count == 21
    assert reconciliation.matched_balance_count == 21
    assert reconciliation.mismatched_balance_count == 0


def test_real_statement_is_reconciled(
    real_reconciliation: dict[str, Any],
) -> None:
    reconciliation = real_reconciliation[
        "reconciliation"
    ]

    assert reconciliation.status == "reconciled"
    assert reconciliation.is_reconciled is True
    assert reconciliation.warnings == []


def test_unmatched_detail_warnings_are_preserved(
    real_reconciliation: dict[str, Any],
) -> None:
    warnings = real_reconciliation[
        "consolidation"
    ]["warnings"]

    assert warnings == [
        "unmatched_detail_transaction_at_sequence_27",
        "unmatched_detail_transaction_at_sequence_29",
        "unmatched_detail_transaction_at_sequence_30",
        "unmatched_detail_transaction_at_sequence_33",
    ]


def test_real_result_serialization(
    real_reconciliation: dict[str, Any],
) -> None:
    serialized = real_reconciliation[
        "reconciliation"
    ].as_dict()

    assert serialized["opening_balance"] == "69.96"
    assert serialized["closing_balance"] == "586.71"
    assert (
        serialized[
            "calculated_closing_balance"
        ]
        == "586.71"
    )
    assert serialized["total_debits"] == "1359.53"
    assert serialized["total_credits"] == "1876.28"
    assert serialized["balance_difference"] == "0.00"
    assert serialized["status"] == "reconciled"

