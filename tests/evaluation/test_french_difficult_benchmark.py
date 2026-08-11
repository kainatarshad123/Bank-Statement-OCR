from __future__ import annotations

from pathlib import Path

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


FRENCH_STATEMENT = Path(
    "validation_pdfs/french/difficult/french_difficult_01.pdf"
)


def test_french_difficult_statement_pipeline() -> None:
    outcome = process_statement_safely(
        FRENCH_STATEMENT,
        enable_fallback=False,
    )

    assert outcome.succeeded
    assert outcome.result is not None

    result = outcome.result
    metadata = result["metadata"]
    reconciliation = result["reconciliation"]

    assert result["transaction_count"] == 13
    assert metadata["languages"] == ["French"]

    assert reconciliation["opening_balance"] == "-25.00"
    assert reconciliation["closing_balance"] == "78.00"
    assert (
        reconciliation["calculated_closing_balance"]
        == "78.00"
    )
    assert reconciliation["balance_difference"] == "0.00"
    assert reconciliation["status"] == "reconciled"
    assert reconciliation["transaction_count"] == 13

    assert outcome.extraction_routing is not None
    assert outcome.extraction_routing["route"] == "native_text"

    fallback = outcome.extraction_routing["fallback"]
    assert fallback["used"] is False
    assert (
        fallback["decision"]["reason"]
        == "deterministic_result_is_fully_reconciled"
    )


def test_french_difficult_statement_is_not_italian() -> None:
    outcome = process_statement_safely(
        FRENCH_STATEMENT,
        enable_fallback=False,
    )

    assert outcome.result is not None
    assert (
        "Italian"
        not in outcome.result["metadata"]["languages"]
    )
