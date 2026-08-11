from __future__ import annotations

import json
from pathlib import Path

from experiments.reconciliation.reconcile_statement_totals import (
    reconcile_statement_totals,
)
from experiments.transactions.normalize_transactions import (
    normalize_transaction_records,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OCR_RESULT_PATH = (
    PROJECT_ROOT / "ocr_pipeline_result.json"
)

METADATA_RESULT_PATH = (
    PROJECT_ROOT / "statement_metadata_result.json"
)


def main() -> None:
    ocr_payload = json.loads(
        OCR_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )

    metadata = json.loads(
        METADATA_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )

    parsed_transactions = ocr_payload[
        "parser_result"
    ]["transactions"]

    currency = metadata["currency"]["value"]
    opening_balance = metadata[
        "opening_balance"
    ]["value"]
    closing_balance = metadata[
        "closing_balance"
    ]["value"]

    normalized_transactions = (
        normalize_transaction_records(
            parsed_transactions,
            currency=currency,
            statement_year=None,
            extraction_method="ocr",
        )
    )

    result = reconcile_statement_totals(
        normalized_transactions,
        opening_balance=opening_balance,
        closing_balance=closing_balance,
        currency=currency,
    )

    print("=== REAL STATEMENT RECONCILIATION ===")
    print(
        "Parsed transactions:",
        len(parsed_transactions),
    )
    print(
        "Normalized transactions:",
        len(normalized_transactions),
    )
    print(
        "Opening balance:",
        result.opening_balance,
    )
    print(
        "Reported closing balance:",
        result.closing_balance,
    )
    print(
        "Calculated closing balance:",
        result.calculated_closing_balance,
    )
    print(
        "Total debits:",
        result.total_debits,
    )
    print(
        "Total credits:",
        result.total_credits,
    )
    print(
        "Balance difference:",
        result.balance_difference,
    )
    print(
        "Checked balances:",
        result.checked_balance_count,
    )
    print(
        "Matched balances:",
        result.matched_balance_count,
    )
    print(
        "Mismatched balances:",
        result.mismatched_balance_count,
    )
    print("Status:", result.status)

    print()
    print("Warnings:")

    if result.warnings:
        for warning in result.warnings:
            print("-", warning)
    else:
        print("- none")

    print()
    print("=== TRANSACTION BALANCE CHECKS ===")

    for check in result.balance_checks:
        print(
            f"#{check.transaction_index}: "
            f"expected={check.expected_balance}, "
            f"reported={check.reported_balance}, "
            f"difference={check.difference}, "
            f"status={check.status}, "
            f"warning={check.warning}"
        )


if __name__ == "__main__":
    main()