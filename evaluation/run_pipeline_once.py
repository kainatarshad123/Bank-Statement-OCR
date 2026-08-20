from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any


# ============================================================
# Recon project paths
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from evaluation.attempt_logger import log_processing_attempt
from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


REPORT_DIRECTORY = PROJECT_ROOT / "evaluation" / "reports"


# ============================================================
# JSON conversion
# ============================================================

def to_json_safe(value: Any) -> Any:
    """
    Convert Recon pipeline objects into JSON-serializable data.
    """

    if value is None:
        return None

    if is_dataclass(value) and not isinstance(value, type):
        return to_json_safe(asdict(value))

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, dict):
        return {
            str(key): to_json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple, set)):
        return [
            to_json_safe(item)
            for item in value
        ]

    if hasattr(value, "model_dump"):
        return to_json_safe(
            value.model_dump()
        )

    if hasattr(value, "to_dict"):
        return to_json_safe(
            value.to_dict()
        )

    if hasattr(value, "__dict__"):
        return to_json_safe(
            vars(value)
        )

    return value


# ============================================================
# Production pipeline execution
# ============================================================

def run_statement(
    statement_path: Path,
    *,
    currency: str | None = None,
    statement_year: int | None = None,
) -> dict[str, Any]:
    """
    Run one bank statement through Recon's real production-safe pipeline.
    """

    outcome = process_statement_safely(
        statement_path,
        currency=currency,
        statement_year=statement_year,
    )

    if hasattr(outcome, "as_dict"):
        result = to_json_safe(
            outcome.as_dict()
        )
    else:
        result = to_json_safe(
            outcome
        )

    if not isinstance(result, dict):
        raise TypeError(
            "Recon processing outcome did not produce a dictionary."
        )

    return result


# ============================================================
# Helpers
# ============================================================

def get_selected_route(
    result: dict[str, Any],
) -> str | None:
    routing = result.get(
        "extraction_routing"
    )

    if not isinstance(routing, dict):
        return None

    route = routing.get("route")

    if route is None:
        route = routing.get(
            "selected_route"
        )

    if route is None:
        return None

    return str(route)


def get_transaction_count(
    result: dict[str, Any],
) -> int | None:
    pipeline_result = result.get(
        "result"
    )

    if not isinstance(
        pipeline_result,
        dict,
    ):
        return None

    transactions = pipeline_result.get(
        "transactions"
    )

    if not isinstance(
        transactions,
        list,
    ):
        return None

    return len(transactions)


# ============================================================
# CLI
# ============================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run one bank statement through Recon's "
            "production-safe processing pipeline and save "
            "the raw result for evaluation."
        )
    )

    parser.add_argument(
        "statement",
        type=Path,
        help=(
            "Path to a PDF, JPG, JPEG, PNG, TIFF, "
            "or other supported bank statement."
        ),
    )

    parser.add_argument(
        "--currency",
        default=None,
        help=(
            "Optional currency override, for example "
            "PKR, USD, GBP, EUR, INR, or IDR."
        ),
    )

    parser.add_argument(
        "--statement-year",
        type=int,
        default=None,
        help=(
            "Optional statement year used when the "
            "document contains partial dates."
        ),
    )

    args = parser.parse_args()

    statement_path = (
        args.statement
        .expanduser()
        .resolve()
    )

    if not statement_path.exists():
        raise SystemExit(
            f"Statement does not exist: "
            f"{statement_path}"
        )

    if not statement_path.is_file():
        raise SystemExit(
            f"Statement path is not a file: "
            f"{statement_path}"
        )

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    print()
    print(
        "Running Recon production pipeline..."
    )
    print(
        f"Input: {statement_path}"
    )
    print()

    result = run_statement(
        statement_path,
        currency=args.currency,
        statement_year=args.statement_year,
    )

    # --------------------------------------------------------
    # Reliability logging
    # --------------------------------------------------------
    #
    # Every processing attempt is appended permanently to
    # processing_attempts.jsonl.
    #
    # Unlike *_raw_result.json, the attempt history is never
    # overwritten.
    #

    try:
        log_processing_attempt(
            statement_path=statement_path,
            result=result,
        )
    except Exception as exc:
        # Evaluation logging must not invalidate a successful
        # Recon processing result.
        print(
            "WARNING: Could not write reliability log: "
            f"{type(exc).__name__}: {exc}"
        )

    # --------------------------------------------------------
    # Latest raw result
    # --------------------------------------------------------

    report_path = (
        REPORT_DIRECTORY
        / (
            f"{statement_path.stem}"
            "_raw_result.json"
        )
    )

    report_path.write_text(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )

    processing_status = result.get(
        "processing_status"
    )

    succeeded = result.get(
        "succeeded"
    )

    selected_route = (
        get_selected_route(result)
    )

    warnings = result.get(
        "warnings"
    )

    warning_count = (
        len(warnings)
        if isinstance(warnings, list)
        else 0
    )

    transaction_count = (
        get_transaction_count(result)
    )

    print(
        "=" * 60
    )
    print(
        "RECON — EVALUATION PIPELINE RUN"
    )
    print(
        "=" * 60
    )

    print(
        f"Statement:           "
        f"{statement_path.name}"
    )

    print(
        f"Processing status:   "
        f"{processing_status}"
    )

    print(
        f"Succeeded:           "
        f"{succeeded}"
    )

    print(
        f"Selected route:      "
        f"{selected_route}"
    )

    print(
        f"Transactions:        "
        f"{transaction_count}"
    )

    print(
        f"Warnings:            "
        f"{warning_count}"
    )

    print(
        f"Raw result:          "
        f"{report_path}"
    )

    print(
        f"Reliability log:     "
        f"{REPORT_DIRECTORY / 'processing_attempts.jsonl'}"
    )

    print(
        "=" * 60
    )


if __name__ == "__main__":
    main()