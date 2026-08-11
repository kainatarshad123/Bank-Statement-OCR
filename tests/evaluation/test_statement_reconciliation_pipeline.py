from __future__ import annotations

import json
from pathlib import Path

import pytest

from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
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
def real_pipeline_result() -> dict:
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

    transactions = ocr_payload[
        "parser_result"
    ]["transactions"]

    return reconcile_statement(
        transactions,
        metadata,
        statement_year=None,
        extraction_method="ocr",
    )


def test_pipeline_rejects_non_list_transactions() -> None:
    with pytest.raises(
        TypeError,
        match="transactions must be a list",
    ):
        reconcile_statement(
            {},
            {},
        )


def test_pipeline_rejects_non_dict_metadata() -> None:
    with pytest.raises(
        TypeError,
        match="metadata must be a dictionary",
    ):
        reconcile_statement(
            [],
            [],
        )


def test_pipeline_consolidates_real_transactions(
    real_pipeline_result: dict,
) -> None:
    consolidation = real_pipeline_result[
        "consolidation"
    ]

    assert consolidation[
        "original_transaction_count"
    ] == 33

    assert consolidation[
        "ledger_transaction_count"
    ] == 21

    assert consolidation[
        "detail_transaction_count"
    ] == 12


def test_pipeline_duplicate_statistics(
    real_pipeline_result: dict,
) -> None:
    consolidation = real_pipeline_result[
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


def test_pipeline_returns_21_normalized_transactions(
    real_pipeline_result: dict,
) -> None:
    assert len(
        real_pipeline_result["transactions"]
    ) == 21


def test_pipeline_reconciles_real_balances(
    real_pipeline_result: dict,
) -> None:
    reconciliation = real_pipeline_result[
        "reconciliation"
    ]

    assert reconciliation[
        "opening_balance"
    ] == "69.96"

    assert reconciliation[
        "closing_balance"
    ] == "586.71"

    assert reconciliation[
        "calculated_closing_balance"
    ] == "586.71"

    assert reconciliation[
        "balance_difference"
    ] == "0.00"


def test_pipeline_returns_real_totals(
    real_pipeline_result: dict,
) -> None:
    reconciliation = real_pipeline_result[
        "reconciliation"
    ]

    assert reconciliation[
        "total_debits"
    ] == "1359.53"

    assert reconciliation[
        "total_credits"
    ] == "1876.28"


def test_pipeline_running_balances_match(
    real_pipeline_result: dict,
) -> None:
    reconciliation = real_pipeline_result[
        "reconciliation"
    ]

    assert reconciliation[
        "checked_balance_count"
    ] == 21

    assert reconciliation[
        "matched_balance_count"
    ] == 21

    assert reconciliation[
        "mismatched_balance_count"
    ] == 0


def test_pipeline_status_is_reconciled(
    real_pipeline_result: dict,
) -> None:
    assert real_pipeline_result[
        "pipeline_status"
    ] == "reconciled"

    assert real_pipeline_result[
        "reconciliation"
    ]["status"] == "reconciled"


def test_pipeline_preserves_consolidation_warnings(
    real_pipeline_result: dict,
) -> None:
    warnings = real_pipeline_result["warnings"]

    assert warnings == [
        "unmatched_detail_transaction_at_sequence_27",
        "unmatched_detail_transaction_at_sequence_29",
        "unmatched_detail_transaction_at_sequence_30",
        "unmatched_detail_transaction_at_sequence_33",
    ]
