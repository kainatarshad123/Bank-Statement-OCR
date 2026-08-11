from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.pipeline.process_statement_auto import (
    process_statement_auto,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Automatically route and process a bank statement."
        )
    )
    parser.add_argument(
        "pdf_path",
        help="Path to the statement PDF.",
    )
    parser.add_argument(
        "--output",
        default="final_statement_auto_result.json",
        help="Output JSON path.",
    )
    parser.add_argument(
        "--currency",
        default=None,
        help="Optional currency hint.",
    )
    parser.add_argument(
        "--statement-year",
        type=int,
        default=None,
    )

    arguments = parser.parse_args()

    result, decision = process_statement_auto(
        arguments.pdf_path,
        currency=arguments.currency,
        statement_year=arguments.statement_year,
    )

    payload = result.as_dict()
    payload["extraction_routing"] = (
        decision.as_dict()
    )

    output_path = Path(
        arguments.output
    ).expanduser().resolve()
    output_path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print("Output:", output_path)
    print("Selected route:", decision.route)
    print("Route reason:", decision.reason)
    print(
        "Processing status:",
        result.processing_status,
    )
    print(
        "Transactions:",
        result.transaction_count,
    )
    print("Reconciled:", result.is_reconciled)


if __name__ == "__main__":
    main()