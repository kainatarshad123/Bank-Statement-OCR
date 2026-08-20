from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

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

@pytest.fixture(scope="module")
def parsed_transactions() -> list[dict[str, Any]]:
    payload = json.loads(
        OCR_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )

    transactions = payload[
        "parser_result"
    ]["transactions"]

    assert isinstance(transactions, list)

    return transactions


@pytest.fixture(scope="module")
def normalized_transactions(
    parsed_transactions: list[dict[str, Any]],
):
    return normalize_transaction_records(
        parsed_transactions,
        currency="USD",
        statement_year=None,
        extraction_method="ocr",
    )


def test_real_parser_produces_33_transactions(
    parsed_transactions: list[dict[str, Any]],
) -> None:
    assert len(parsed_transactions) == 33


def test_all_transactions_are_normalized(
    normalized_transactions,
) -> None:
    assert len(normalized_transactions) == 33

    assert [
        transaction.transaction_index
        for transaction in normalized_transactions
    ] == list(range(1, 34))


def test_first_transaction_is_normalized_correctly(
    normalized_transactions,
) -> None:
    first = normalized_transactions[0]

    assert first.raw_date == "10/02"
    assert first.transaction_date is None
    assert first.description == "POS PURCHASE"

    assert str(first.amount) == "4.23"
    assert str(first.debit) == "4.23"
    assert first.credit is None
    assert str(first.balance) == "65.73"

    assert first.transaction_type == "debit"
    assert first.currency == "USD"


def test_partial_dates_require_review(
    normalized_transactions,
) -> None:
    first = normalized_transactions[0]

    assert first.status == "review_required"

    assert (
        "transaction_date_year_missing"
        in first.warnings
    )


def test_real_source_coordinates_are_preserved(
    normalized_transactions,
) -> None:
    first = normalized_transactions[0]
    source = first.source
    box = source.bounding_box

    assert source.page_number == 1
    assert source.extraction_method == "ocr"
    assert source.confidence == pytest.approx(0.85)

    assert box["x0"] == pytest.approx(65.04)
    assert box["y0"] == pytest.approx(565.44)
    assert box["x1"] == pytest.approx(533.76)
    assert box["y1"] == pytest.approx(571.44)

    assert box["page_width"] == pytest.approx(612.0)
    assert box["page_height"] == pytest.approx(792.0)
    assert box["coordinate_origin"] == "top_left"


def test_first_source_text_is_reconstructed(
    normalized_transactions,
) -> None:
    source_text = (
        normalized_transactions[0]
        .source
        .source_text
    )

    assert source_text == (
        "10/02 POS PURCHASE 4.23 65.73"
    )


def test_all_transactions_have_valid_sources(
    normalized_transactions,
) -> None:
    for transaction in normalized_transactions:
        source = transaction.source
        box = source.bounding_box

        assert source.page_number >= 1
        assert source.source_text.strip()
        assert 0.0 <= source.confidence <= 1.0

        assert float(box["x1"]) > float(box["x0"])
        assert float(box["y1"]) > float(box["y0"])


def test_no_transaction_is_silently_invalid(
    normalized_transactions,
) -> None:
    invalid_transactions = [
        transaction
        for transaction in normalized_transactions
        if transaction.status == "invalid"
    ]

    for transaction in invalid_transactions:
        assert transaction.warnings


def test_serialized_transaction_uses_decimal_strings(
    normalized_transactions,
) -> None:
    first = normalized_transactions[0].as_dict()

    assert first["amount"] == "4.23"
    assert first["debit"] == "4.23"
    assert first["credit"] is None
    assert first["balance"] == "65.73"


def test_original_parser_identifiers_are_not_exposed(
    normalized_transactions,
) -> None:
    first = normalized_transactions[0].as_dict()

    serialized = str(first)

    assert "transaction_id" not in serialized
    assert "document_id" not in serialized
    assert "account_id" not in serialized

@pytest.mark.parametrize(
    "description",
    (
        "Opening balance",
        "Starting balance",
        "Balance Brought Forward",
        "Balance B/F",
        "Closing balance",
        "Ending balance",
        "Balance Carried Forward",
        "Balance C/F",
    ),
)
def test_balance_only_ledger_markers_are_not_transactions(
    description: str,
) -> None:
    rows = [
        {
            "page_number": 1,
            "description": description,
            "balance": "100.00",
        }
    ]

    normalized = normalize_transaction_records(
        rows,
        currency="USD",
        statement_year=2026,
        extraction_method="ocr",
    )

    assert normalized == []


def test_balance_marker_words_do_not_remove_real_transaction(
) -> None:
    rows = [
        {
            "page_number": 1,
            "date": "2026-08-02",
            "description": "Opening balance adjustment",
            "credit": "10.00",
            "balance": "110.00",
        }
    ]

    normalized = normalize_transaction_records(
        rows,
        currency="USD",
        statement_year=2026,
        extraction_method="ocr",
    )

    assert len(normalized) == 1

    transaction = normalized[0]

    assert transaction.transaction_index == 1
    assert transaction.description == (
        "Opening balance adjustment"
    )
    assert str(transaction.credit) == "10.00"
    assert transaction.debit is None
    assert str(transaction.balance) == "110.00"


def test_balance_marker_filter_renumbers_transactions(
) -> None:
    rows = [
        {
            "page_number": 1,
            "description": "Starting balance",
            "balance": "100.00",
        },
        {
            "page_number": 1,
            "date": "2026-08-02",
            "description": "Card purchase",
            "debit": "5.00",
            "balance": "95.00",
        },
        {
            "page_number": 1,
            "description": "Balance Carried Forward",
            "balance": "95.00",
        },
        {
            "page_number": 1,
            "date": "2026-08-03",
            "description": "Salary payment",
            "credit": "10.00",
            "balance": "105.00",
        },
    ]

    normalized = normalize_transaction_records(
        rows,
        currency="USD",
        statement_year=2026,
        extraction_method="ocr",
    )

    assert len(normalized) == 2

    assert [
        transaction.transaction_index
        for transaction in normalized
    ] == [1, 2]

    assert [
        transaction.description
        for transaction in normalized
    ] == [
        "Card purchase",
        "Salary payment",
    ]