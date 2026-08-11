from __future__ import annotations

from pathlib import Path

import pytest

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

NATIVE_LONG_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "chinese_simplified"
    / "native"
    / "chinese_simplified_native_long_statement.pdf"
)

DIFFICULT_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "chinese_simplified"
    / "difficult"
    / "chinese_simplified_difficult_statement.pdf"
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
            "125000.00",
            "95343.00",
            "136497.00",
            "166154.00",
        ),
        (
            DIFFICULT_PDF,
            55,
            "2026-09-01",
            "2026-09-30",
            "175000.00",
            "124784.50",
            "199994.00",
            "250209.50",
        ),
    ],
)
def test_chinese_simplified_native_benchmarks(
    pdf_path: Path,
    expected_transaction_count: int,
    expected_start_date: str,
    expected_end_date: str,
    expected_opening: str,
    expected_debits: str,
    expected_credits: str,
    expected_closing: str,
) -> None:
    outcome = process_statement_safely(
        pdf_path,
        currency="CNY",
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

    assert len(transactions) == expected_transaction_count
    assert reconciliation["transaction_count"] == expected_transaction_count

    assert metadata["languages"] == ["Chinese Simplified"]
    assert metadata["country_code"]["value"] == "CN"
    assert metadata["currency"]["value"] == "CNY"

    assert (
        metadata["statement_start_date"]["value"]
        == expected_start_date
    )
    assert (
        metadata["statement_end_date"]["value"]
        == expected_end_date
    )

    assert (
        str(metadata["opening_balance"]["value"])
        == expected_opening
    )
    assert (
        str(metadata["closing_balance"]["value"])
        == expected_closing
    )

    assert reconciliation["opening_balance"] == expected_opening
    assert reconciliation["closing_balance"] == expected_closing
    assert reconciliation["total_debits"] == expected_debits
    assert reconciliation["total_credits"] == expected_credits

    assert (
        reconciliation["calculated_closing_balance"]
        == expected_closing
    )

    assert reconciliation["balance_difference"] == "0.00"
    assert reconciliation["status"] == "reconciled"
    assert reconciliation["is_reconciled"] is True
    assert reconciliation["has_balance_mismatches"] is False

    assert (
        reconciliation["checked_balance_count"]
        == expected_transaction_count
    )
    assert (
        reconciliation["matched_balance_count"]
        == expected_transaction_count
    )
    assert reconciliation["mismatched_balance_count"] == 0
    assert reconciliation["warnings"] == []


def test_chinese_simplified_missing_optional_metadata_is_reviewed() -> None:
    outcome = process_statement_safely(
        NATIVE_LONG_PDF,
        currency="CNY",
    )

    payload = outcome.as_dict()
    metadata = payload["result"]["metadata"]

    assert metadata["bank_name"]["value"] == "中国示例银行"
    assert metadata["masked_account_number"]["value"] == "************5678"

    assert metadata["account_holder_name"]["value"] is None
    assert metadata["account_type"]["value"] is None

    assert metadata["review_status"] == "review_required"

    warnings = metadata["metadata_warnings"]

    assert "account_holder_name_missing" in warnings
    assert "account_type_missing" in warnings