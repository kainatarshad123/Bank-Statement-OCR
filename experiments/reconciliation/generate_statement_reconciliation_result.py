from __future__ import annotations

import json
from pathlib import Path

from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OCR_RESULT_PATH = PROJECT_ROOT / "ocr_pipeline_result.json"
METADATA_RESULT_PATH = (
    PROJECT_ROOT / "statement_metadata_result.json"
)
OUTPUT_PATH = (
    PROJECT_ROOT / "statement_reconciliation_result.json"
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

    transactions = ocr_payload[
        "parser_result"
    ]["transactions"]

    result = reconcile_statement(
        transactions,
        metadata,
        statement_year=None,
        extraction_method="ocr",
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print("Output:", OUTPUT_PATH.resolve())
    print(
        "Pipeline status:",
        result["pipeline_status"],
    )
    print(
        "Ledger transactions:",
        result["consolidation"][
            "ledger_transaction_count"
        ],
    )
    print(
        "Calculated closing balance:",
        result["reconciliation"][
            "calculated_closing_balance"
        ],
    )
    print(
        "Balance difference:",
        result["reconciliation"][
            "balance_difference"
        ],
    )


if __name__ == "__main__":
    main()