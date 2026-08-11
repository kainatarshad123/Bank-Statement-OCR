from __future__ import annotations

import json
from pathlib import Path

from evaluation_tools.result_adapter import (
    adapt_processing_result,
    adapt_transaction,
    get_metadata_value,
    get_primary_language,
    get_result_payload,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULT_PATH = (
    PROJECT_ROOT
    / "development_artifacts"
    / "generated_results"
    / "final_safe_statement_result.json"
)


def load_result() -> dict:
    with RESULT_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_get_result_payload_uses_nested_result() -> None:
    data = {"result": {"transaction_count": 2}}

    assert get_result_payload(data) == {
        "transaction_count": 2
    }


def test_get_result_payload_accepts_direct_result() -> None:
    data = {"transaction_count": 2}

    assert get_result_payload(data) == data


def test_get_metadata_value_from_structured_field() -> None:
    value = {
        "value": "USD",
        "confidence": 0.94,
    }

    assert get_metadata_value(value) == "USD"


def test_get_metadata_value_from_plain_field() -> None:
    assert get_metadata_value("USD") == "USD"
    assert get_metadata_value(None) is None


def test_get_primary_language_from_list() -> None:
    assert get_primary_language(
        {"languages": ["English", "French"]}
    ) == "English"


def test_get_primary_language_from_string() -> None:
    assert get_primary_language(
        {"languages": "English"}
    ) == "English"


def test_get_primary_language_from_structured_field() -> None:
    metadata = {
        "languages": {
            "value": ["English", "French"],
            "confidence": 0.90,
        }
    }

    assert get_primary_language(metadata) == "English"


def test_adapt_transaction_reads_source_fields() -> None:
    transaction = {
        "transaction_index": 1,
        "description": "Salary Credit",
        "source": {
            "page_number": 2,
            "bounding_box": {
                "x0": 1,
                "y0": 2,
                "x1": 3,
                "y1": 4,
            },
        },
    }

    adapted = adapt_transaction(transaction)

    assert adapted["transaction_index"] == 1
    assert adapted["page_number"] == 2
    assert adapted["bounding_box"]["x0"] == 1


def test_adapt_real_processing_result() -> None:
    adapted = adapt_processing_result(load_result())

    assert adapted["transaction_count"] == 21
    assert len(adapted["transactions"]) == 21
    assert adapted["currency"] == "USD"
    assert adapted["transactions"][0]["page_number"] == 1
    assert adapted["transactions"][0]["debit"] == "4.23"
