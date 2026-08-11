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
    / "korean"
    / "native"
    / "korean_native_long_statement.pdf"
)

DIFFICULT_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "korean"
    / "difficult"
    / "korean_difficult_statement.pdf"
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
            Decimal("4200000.00"),
            Decimal("95341.00"),
            Decimal("136497.00"),
            Decimal("4241156.00"),
        ),
        (
            DIFFICULT_PDF,
            55,
            "2026-09-01",
            "2026-09-30",
            Decimal("4250000.00"),
            Decimal("124782.00"),
            Decimal("199994.00"),
            Decimal("4325212.00"),
        ),
    ],
)
def test_korean_native_benchmarks(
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
        currency="KRW",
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
    assert (
        reconciliation["transaction_count"]
        == expected_transaction_count
    )

    # Metadata
    assert metadata["languages"] == ["Korean"]
    assert metadata["country_code"]["value"] == "KR"
    assert metadata["currency"]["value"] == "KRW"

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


def test_korean_footer_does_not_contaminate_last_transaction() -> None:
    outcome = process_statement_safely(
        NATIVE_LONG_PDF,
        currency="KRW",
    )

    payload = outcome.as_dict()
    transactions = payload["result"]["transactions"]

    assert len(transactions) == 40

    last_transaction = transactions[-1]

    assert last_transaction["raw_description"] == "환불 입금"

    description = last_transaction["raw_description"]

    assert "합성" not in description
    assert "실제 은행 계좌가 아닙니다" not in description
    assert "출금 합계" not in description
    assert "입금 합계" not in description
    assert "기말 잔액" not in description