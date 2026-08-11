from pathlib import Path

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


ARABIC_STATEMENT = Path(
    "validation_pdfs/arabic/native/arabic_native_long_statement.pdf"
)


def test_arabic_native_benchmark() -> None:
    outcome = process_statement_safely(
        ARABIC_STATEMENT,
        currency="SAR",
        date_order="DMY",
    )

    assert outcome.succeeded is True
    assert outcome.result is not None
    assert outcome.extraction_routing is not None

    result = outcome.result
    metadata = result["metadata"]
    routing = outcome.extraction_routing
    transactions = result["transactions"]
    reconciliation = result["reconciliation"]

    # Routing
    assert routing["route"] == "native_text"

    # Transaction count
    assert len(transactions) == 40

    # Metadata
    assert metadata["languages"] == ["Arabic"]
    assert metadata["country_code"]["value"] == "SA"
    assert metadata["currency"]["value"] == "SAR"

    # Statement period
    assert metadata["statement_start_date"]["value"] == "2026-08-01"
    assert metadata["statement_end_date"]["value"] == "2026-08-31"

    # Statement balances
    assert str(metadata["opening_balance"]["value"]) == "725000.00"
    assert str(metadata["closing_balance"]["value"]) == "830000.00"

    # Financial reconciliation
    assert reconciliation["status"] == "reconciled"
    assert reconciliation["is_reconciled"] is True

    assert reconciliation["opening_balance"] == "725000.00"
    assert reconciliation["closing_balance"] == "830000.00"
    assert (
        reconciliation["calculated_closing_balance"]
        == "830000.00"
    )

    assert reconciliation["total_debits"] == "92700.00"
    assert reconciliation["total_credits"] == "197700.00"
    assert reconciliation["balance_difference"] == "0.00"

    assert reconciliation["transaction_count"] == 40
    assert reconciliation["checked_balance_count"] == 40
    assert reconciliation["matched_balance_count"] == 40
    assert reconciliation["mismatched_balance_count"] == 0
    assert reconciliation["has_balance_mismatches"] is False
    assert reconciliation["currency"] == "SAR"
    assert reconciliation["warnings"] == []

    # All running-balance checks
    balance_checks = reconciliation["balance_checks"]

    assert len(balance_checks) == 40

    for check in balance_checks:
        assert check["status"] == "matched"
        assert check["difference"] == "0.00"
        assert check["warning"] is None

    # First transaction
    first = transactions[0]

    assert first["raw_date"] == "01/08/2026"
    assert first["transaction_date"] == "2026-08-01"
    assert first["debit"] == "4200.00"
    assert first["credit"] is None
    assert first["balance"] == "720800.00"

    # Last transaction
    last = transactions[-1]

    assert last["raw_date"] == "20/08/2026"
    assert last["transaction_date"] == "2026-08-20"
    assert last["debit"] is None
    assert last["credit"] == "9000.00"
    assert last["balance"] == "830000.00"
    assert last["raw_description"] == "إضافي دخل"