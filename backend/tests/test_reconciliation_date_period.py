from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


def test_reconciliation_uses_statement_period_for_dmy_dates() -> None:
    metadata = {
        "currency": {
            "value": "EUR",
        },
        "statement_start_date": {
            "value": "2026-07-01",
        },
        "statement_end_date": {
            "value": "2026-07-31",
        },
        "opening_balance": {
            "value": "100.00",
        },
        "closing_balance": {
            "value": "90.00",
        },
    }

    # Use the same transaction shape produced by Recon's
    # native/generic parser so ledger consolidation is exercised too.
    transactions = [
        {
            "sequence_number": 1,
            "transaction_date": "04.07.2026",
            "posting_date": None,
            "value_date": None,

            "raw_description": "Test debit",
            "cleaned_description": "Test debit",

            "raw_debit": "10.00",
            "raw_credit": None,
            "raw_amount": None,
            "raw_balance": "90.00",

            "debit": "10.00",
            "credit": None,
            "signed_amount": "-10.00",
            "running_balance": "90.00",

            "currency": "EUR",
            "page_number": 1,
            "source_bounding_box": None,
            "field_sources": {},

            "extraction_method": "native_text",
            "parser_id": "test_parser",
            "parser_version": "1.0",

            "field_confidence": {},
            "row_confidence": 0.85,

            "reconciliation_status": "unknown",
            "duplicate_status": "not_evaluated",
            "review_status": "not_required",
            "correction_status": "not_corrected",

            "amount_interpretation": "explicit_columns",
        }
    ]

    result = reconcile_statement(
        transactions,
        metadata,
        extraction_method="native_text",
        date_order="MDY",
    )

    # First prove the row survived the same consolidation stage
    # used by the real production pipeline.
    assert (
        result["consolidation"]["ledger_transaction_count"]
        == 1
    )

    normalized = result["transactions"]

    assert len(normalized) == 1

    assert (
        normalized[0]["transaction_date"]
        == "2026-07-04"
    )

    assert normalized[0]["status"] == "valid"

    assert (
        result["reconciliation"]["is_reconciled"]
        is True
    )