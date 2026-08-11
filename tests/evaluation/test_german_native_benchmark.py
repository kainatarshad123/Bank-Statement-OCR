from __future__ import annotations

from pathlib import Path

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


GERMAN_STATEMENT = Path(
    "validation_pdfs/german/native/german_native_01.pdf"
)


def test_german_native_statement_pipeline() -> None:
    outcome = process_statement_safely(
        GERMAN_STATEMENT,
        enable_fallback=False,
    )

    assert outcome.succeeded
    assert outcome.result is not None

    result = outcome.result
    metadata = result["metadata"]
    reconciliation = result["reconciliation"]

    assert result["transaction_count"] == 5
    assert metadata["languages"] == ["German"]

    assert reconciliation["opening_balance"] == "3250.00"
    assert reconciliation["closing_balance"] == "4507.00"
    assert (
        reconciliation["calculated_closing_balance"]
        == "4507.00"
    )
    assert reconciliation["balance_difference"] == "0.00"
    assert reconciliation["status"] == "reconciled"

    assert reconciliation["checked_balance_count"] == 5
    assert reconciliation["matched_balance_count"] == 5
    assert reconciliation["mismatched_balance_count"] == 0

    assert outcome.extraction_routing is not None
    assert outcome.extraction_routing["route"] == "native_text"

    fallback = outcome.extraction_routing["fallback"]
    assert fallback["used"] is False
    assert (
        fallback["decision"]["reason"]
        == "deterministic_result_is_fully_reconciled"
    )
