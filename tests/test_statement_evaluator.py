from __future__ import annotations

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
                    "value": "Sample Bank"
                },
                "account_holder_name": {
                    "value": "Sample User"
                },
                "masked_account_number": {
                    "value": "****1234"
                },
                "account_type": {
                    "value": "Current Account"
                },
                "country_code": {
                    "value": "PK"
                },
                "languages": {
                    "value": ["English"]
                },
                "currency": {
                    "value": "PKR"
                },
                "statement_start_date": {
                    "value": "2026-07-01"
                },
                "statement_end_date": {
                    "value": "2026-07-31"
                },
                "opening_balance": {
                    "value": "1000.00"
                },
                "closing_balance": {
                    "value": "1500.00"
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


def test_evaluate_perfect_statement() -> None:
    evaluation = evaluate_statement(
        build_expected(),
        build_actual(),
    )

    assert evaluation.document_summary.overall_accuracy == 1.0
    assert evaluation.transaction_summary.overall_accuracy == 1.0
    assert evaluation.expected_transaction_count == 1
    assert evaluation.actual_transaction_count == 1
    assert evaluation.transaction_count_difference == 0


def test_evaluate_detects_transaction_count_difference() -> None:
    actual = build_actual()
    actual["result"]["transactions"] = []
    actual["result"]["transaction_count"] = 0

    evaluation = evaluate_statement(
        build_expected(),
        actual,
    )

    assert evaluation.expected_transaction_count == 1
    assert evaluation.actual_transaction_count == 0
    assert evaluation.transaction_count_difference == -1


def test_evaluate_detects_field_mismatch() -> None:
    actual = build_actual()
    actual["result"]["metadata"]["currency"]["value"] = "USD"

    evaluation = evaluate_statement(
        build_expected(),
        actual,
    )

    currency_comparison = next(
        comparison
        for comparison in evaluation.document_comparisons
        if comparison.field_name == "currency"
    )

    assert currency_comparison.matched is False
