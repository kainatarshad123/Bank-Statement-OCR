from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.pipeline.process_statement import (
    process_scanned_statement,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run the complete scanned-statement pipeline "
            "and save the canonical final JSON result."
        )
    )
    parser.add_argument(
        "pdf_path",
        help="Path to the scanned statement PDF.",
    )
    parser.add_argument(
        "--output",
        default="final_statement_result.json",
        help="Output path for the canonical result JSON.",
    )
    parser.add_argument(
        "--currency",
        default=None,
        help="Optional currency hint such as USD.",
    )
    parser.add_argument(
        "--statement-year",
        type=int,
        default=None,
        help="Optional year used to normalize partial transaction dates.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="PDF rendering resolution.",
    )

    arguments = parser.parse_args()

    result = process_scanned_statement(
        arguments.pdf_path,
        dpi=arguments.dpi,
        currency=arguments.currency,
        statement_year=arguments.statement_year,
    )

    output_path = Path(
        arguments.output
    ).expanduser().resolve()
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    output_path.write_text(
        json.dumps(
            result.as_dict(),
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print("Output:", output_path)
    print(
        "Processing status:",
        result.processing_status,
    )
    print(
        "Transactions:",
        result.transaction_count,
    )
    print(
        "Reconciled:",
        result.is_reconciled,
    )
    print(
        "Calculated closing balance:",
        result.reconciliation.get(
            "calculated_closing_balance"
        ),
    )
    print(
        "Balance difference:",
        result.reconciliation.get(
            "balance_difference"
        ),
    )


if __name__ == "__main__":
    main()