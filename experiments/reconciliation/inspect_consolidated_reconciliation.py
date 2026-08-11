from __future__ import annotations

import json
from pathlib import Path

from experiments.reconciliation.consolidate_transactions import (
    consolidate_transactions,
)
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

    consolidation = consolidate_transactions(
        parsed_transactions
    )

    consolidated_transactions = consolidation[
        "transactions"
    ]

    currency = metadata["currency"]["value"]
    opening_balance = metadata[
        "opening_balance"
    ]["value"]
    closing_balance = metadata[
        "closing_balance"
    ]["value"]

    normalized_transactions = (
        normalize_transaction_records(
            consolidated_transactions,
            currency=currency,
            statement_year=None,
            extraction_method="ocr",
        )
    )

    reconciliation = reconcile_statement_totals(
        normalized_transactions,
        opening_balance=opening_balance,
        closing_balance=closing_balance,
        currency=currency,
    )

    print(
        "=== CONSOLIDATION SUMMARY ==="
    )
    print(
        "Original transactions:",
        len(parsed_transactions),
    )
    print(
        "Ledger transactions:",
        consolidation[
            "ledger_transaction_count"
        ],
    )
    print(
        "Detail transactions:",
        consolidation[
            "detail_transaction_count"
        ],
    )
    print(
        "Exact duplicates:",
        consolidation[
            "exact_duplicate_count"
        ],
    )
    print(
        "Amount corrections:",
        consolidation[
            "corrected_amount_count"
        ],
    )
    print(
        "Unmatched details:",
        consolidation[
            "unmatched_detail_count"
        ],
    )

    print()
    print(
        "Consolidation warnings:"
    )

    if consolidation["warnings"]:
        for warning in consolidation[
            "warnings"
        ]:
            print("-", warning)
    else:
        print("- none")

    print()
    print(
        "=== CONSOLIDATED RECONCILIATION ==="
    )
    print(
        "Normalized transactions:",
        len(normalized_transactions),
    )
    print(
        "Opening balance:",
        reconciliation.opening_balance,
    )
    print(
        "Reported closing balance:",
        reconciliation.closing_balance,
    )
    print(
        "Calculated closing balance:",
        reconciliation.calculated_closing_balance,
    )
    print(
        "Total debits:",
        reconciliation.total_debits,
    )
    print(
        "Total credits:",
        reconciliation.total_credits,
    )
    print(
        "Balance difference:",
        reconciliation.balance_difference,
    )
    print(
        "Checked balances:",
        reconciliation.checked_balance_count,
    )
    print(
        "Matched balances:",
        reconciliation.matched_balance_count,
    )
    print(
        "Mismatched balances:",
        reconciliation.mismatched_balance_count,
    )
    print(
        "Status:",
        reconciliation.status,
    )

    print()
    print(
        "Reconciliation warnings:"
    )

    if reconciliation.warnings:
        for warning in reconciliation.warnings:
            print("-", warning)
    else:
        print("- none")


if __name__ == "__main__":
    main()