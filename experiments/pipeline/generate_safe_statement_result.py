from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Process a bank statement PDF or image through "
            "the complete safe automatic pipeline."
        )
    )

    parser.add_argument(
        "pdf_path",
        help=(
            "Path to the bank-statement PDF or supported image "
            "(.png, .jpg, .jpeg, .tif, .tiff)."
        ),
    )

    parser.add_argument(
        "--output",
        default="final_safe_statement_result.json",
        help="Path for the final JSON result.",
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
        help="Optional trusted statement year.",
    )

    parser.add_argument(
        "--date-order",
        choices=("MDY", "DMY"),
        default="MDY",
        help=(
            "Interpret numeric transaction dates using "
            "month/day/year or day/month/year order."
        ),
    )

    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help=(
            "OCR rendering/logical resolution. Used for scanned PDFs "
            "and statement images."
        ),
    )

    arguments = parser.parse_args()

    outcome = process_statement_safely(
        arguments.pdf_path,
        currency=arguments.currency,
        statement_year=arguments.statement_year,
        dpi=arguments.dpi,
        date_order=arguments.date_order,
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
            outcome.as_dict(),
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print("Output:", output_path)
    print(
        "Processing status:",
        outcome.processing_status,
    )
    print(
        "Succeeded:",
        outcome.succeeded,
    )

    if outcome.extraction_routing:
        print(
            "Selected route:",
            outcome.extraction_routing.get(
                "route"
            ),
        )
        print(
            "Routing reason:",
            outcome.extraction_routing.get(
                "reason"
            ),
        )

    if outcome.result:
        transactions = outcome.result.get(
            "transactions",
            [],
        )
        reconciliation = outcome.result.get(
            "reconciliation",
            {},
        )

        transaction_count = (
            len(transactions)
            if isinstance(transactions, list)
            else 0
        )

        print(
            "Transactions:",
            transaction_count,
        )
        print(
            "Reconciled:",
            reconciliation.get(
                "is_reconciled"
            ),
        )
        print(
            "Calculated closing balance:",
            reconciliation.get(
                "calculated_closing_balance"
            ),
        )
        print(
            "Balance difference:",
            reconciliation.get(
                "balance_difference"
            ),
        )

    if outcome.error:
        print(
            "Error code:",
            outcome.error.code,
        )
        print(
            "Error message:",
            outcome.error.message,
        )


if __name__ == "__main__":
    main()
