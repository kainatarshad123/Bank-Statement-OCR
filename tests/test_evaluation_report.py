from __future__ import annotations

import csv
import json
from pathlib import Path

from evaluation_tools.evaluation_report import (
    build_summary_payload,
    write_comparison_csv,
    write_summary_json,
    write_text_report,
)
from evaluation_tools.statement_evaluator import evaluate_statement


def build_expected() -> dict:
    return {
        "bank_name": "Sample Bank",
        "account_holder": "Sample User",
        "masked_account_number": "****1234",
        "account_type": "Current Account",
        "country": "PK",
        "language": "English",
        "currency": "PKR",
        "statement_start_date": "2026-07-01",
        "statement_end_date": "2026-07-31",
        "opening_balance": "1000.00",
        "closing_balance": "1500.00",
        "expected_status": "completed",
        "expected_reconciled": True,
        "transactions": [
            {
                "transaction_index": 1,
                "transaction_date": "2026-07-05",
                "description": "Salary Credit",
                "transaction_type": "credit",
                "amount": "500.00",
                "debit": None,
                "credit": "500.00",
                "balance": "1500.00",
                "currency": "PKR",
                "page_number": 1,
            }
        ],
    }


def build_actual() -> dict:
    return {
        "result": {
            "metadata": {
                "bank_name": {
                    "value": "Sample Bank",
                },
                "account_holder_name": {
                    "value": "Sample User",
                },
                "masked_account_number": {
                    "value": "****1234",
                },
                "account_type": {
                    "value": "Current Account",
                },
                "country_code": {
                    "value": "PK",
                },
                "languages": {
                    "value": ["English"],
                },
                "currency": {
                    "value": "PKR",
                },
                "statement_start_date": {
                    "value": "2026-07-01",
                },
                "statement_end_date": {
                    "value": "2026-07-31",
                },
                "opening_balance": {
                    "value": "1000.00",
                },
                "closing_balance": {
                    "value": "1500.00",
                },
            },
            "processing_status": "completed",
            "is_reconciled": True,
            "transaction_count": 1,
            "transactions": [
                {
                    "transaction_index": 1,
                    "transaction_date": "2026-07-05",
                    "description": "Salary Credit",
                    "transaction_type": "credit",
                    "amount": "500.00",
                    "debit": None,
                    "credit": "500.00",
                    "balance": "1500.00",
                    "currency": "PKR",
                    "source": {
                        "page_number": 1,
                        "bounding_box": None,
                    },
                }
            ],
        }
    }


def build_evaluation():
    return evaluate_statement(
        build_expected(),
        build_actual(),
    )


def test_build_summary_payload() -> None:
    payload = build_summary_payload(
        "statement_001",
        build_evaluation(),
    )

    assert payload["document_id"] == "statement_001"
    assert (
        payload["document_metrics"]["overall_accuracy"]
        == 1.0
    )
    assert (
        payload["transaction_metrics"]["overall_accuracy"]
        == 1.0
    )
    assert payload["transaction_counts"]["difference"] == 0


def test_write_comparison_csv(tmp_path: Path) -> None:
    output_path = tmp_path / "comparisons.csv"

    write_comparison_csv(
        build_evaluation(),
        output_path,
    )

    with output_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    assert rows
    assert "field_name" in rows[0]
    assert "matched" in rows[0]


def test_write_summary_json(tmp_path: Path) -> None:
    output_path = tmp_path / "summary.json"

    write_summary_json(
        "statement_001",
        build_evaluation(),
        output_path,
    )

    payload = json.loads(
        output_path.read_text(encoding="utf-8")
    )

    assert payload["document_id"] == "statement_001"
    assert payload["transaction_counts"]["expected"] == 1


def test_write_text_report(tmp_path: Path) -> None:
    output_path = tmp_path / "report.txt"

    write_text_report(
        "statement_001",
        build_evaluation(),
        output_path,
    )

    report = output_path.read_text(encoding="utf-8")

    assert "StatementFlow Evaluation Report" in report
    assert "Document ID: statement_001" in report
    assert "Accuracy: 1.0000" in report
    assert "Mismatched fields" in report