from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

NATIVE_LONG_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "japanese"
    / "native"
    / "japanese_native_long_statement.pdf"
)

DIFFICULT_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "japanese"
    / "difficult"
    / "japanese_difficult_statement.pdf"
)


@pytest.mark.parametrize(
    (
        "pdf_path",
        "expected_transaction_count",
        "expected_start_date",
        "expected_end_date",
        "expected_opening",
        "expected_debits",
        "expected_credits",
        "expected_closing",
    ),
    [
        (
            NATIVE_LONG_PDF,
            40,
            "2026-08-01",
            "2026-08-30",
            Decimal("560000.00"),
            Decimal("95341.00"),
            Decimal("136497.00"),
            Decimal("601156.00"),
        ),
        (
            DIFFICULT_PDF,
            55,
            "2026-09-01",
            "2026-09-30",
            Decimal("610000.00"),
            Decimal("124782.00"),
            Decimal("199994.00"),
            Decimal("685212.00"),
        ),
    ],
)
def test_japanese_native_benchmarks(
    pdf_path: Path,
    expected_transaction_count: int,
    expected_start_date: str,
    expected_end_date: str,
    expected_opening: Decimal,
    expected_debits: Decimal,
    expected_credits: Decimal,
    expected_closing: Decimal,
) -> None:
    outcome = process_statement_safely(
        pdf_path,
        currency="JPY",
    )

    payload = outcome.as_dict()

    assert payload["succeeded"] is True
    assert payload["processing_status"] == "review_required"

    routing = payload["extraction_routing"]
    assert routing is not None
    assert routing["route"] == "native_text"

    result = payload["result"]
    assert result is not None

    transactions = result["transactions"]
    metadata = result["metadata"]
    reconciliation = result["reconciliation"]

    # Transactions
    assert len(transactions) == expected_transaction_count

    # Metadata
    assert metadata["languages"] == ["Japanese"]
    assert metadata["country_code"]["value"] == "JP"
    assert metadata["currency"]["value"] == "JPY"

    assert (
        metadata["statement_start_date"]["value"]
        == expected_start_date
    )
    assert (
        metadata["statement_end_date"]["value"]
        == expected_end_date
    )

    assert Decimal(
        str(metadata["opening_balance"]["value"])
    ) == expected_opening

    assert Decimal(
        str(metadata["closing_balance"]["value"])
    ) == expected_closing

    # Statement totals
    assert reconciliation["transaction_count"] == expected_transaction_count

    assert Decimal(
        str(reconciliation["opening_balance"])
    ) == expected_opening

    assert Decimal(
        str(reconciliation["closing_balance"])
    ) == expected_closing

    assert Decimal(
        str(reconciliation["total_debits"])
    ) == expected_debits

    assert Decimal(
        str(reconciliation["total_credits"])
    ) == expected_credits

    assert Decimal(
        str(reconciliation["calculated_closing_balance"])
    ) == expected_closing

    assert Decimal(
        str(reconciliation["balance_difference"])
    ) == Decimal("0.00")

    # Running-balance validation
    assert (
        reconciliation["checked_balance_count"]
        == expected_transaction_count
    )
    assert (
        reconciliation["matched_balance_count"]
        == expected_transaction_count
    )
    assert reconciliation["mismatched_balance_count"] == 0

    assert reconciliation["status"] == "reconciled"
    assert reconciliation["is_reconciled"] is True
    assert reconciliation["has_balance_mismatches"] is False
    assert reconciliation["warnings"] == []