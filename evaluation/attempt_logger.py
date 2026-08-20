from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REPORT_DIRECTORY = (
    Path(__file__).resolve().parent
    / "reports"
)

ATTEMPT_LOG_PATH = (
    REPORT_DIRECTORY
    / "processing_attempts.jsonl"
)


def log_processing_attempt(
    *,
    statement_path: Path,
    result: dict[str, Any],
) -> None:
    """
    Append one Recon processing attempt to the reliability log.

    Existing attempts are never overwritten.
    """

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    error = result.get("error")

    if not isinstance(error, dict):
        error = {}

    routing = result.get(
        "extraction_routing"
    )

    if not isinstance(routing, dict):
        routing = {}

    fallback = routing.get("fallback")

    if not isinstance(fallback, dict):
        fallback = {}

    result_data = result.get("result")

    if not isinstance(result_data, dict):
        result_data = {}

    transactions = result_data.get(
        "transactions"
    )

    transaction_count = (
        len(transactions)
        if isinstance(transactions, list)
        else 0
    )

    record = {
        "timestamp_utc": (
            datetime.now(timezone.utc)
            .isoformat()
        ),
        "document_id": statement_path.stem,
        "filename": statement_path.name,
        "processing_status": (
            result.get("processing_status")
        ),
        "succeeded": bool(
            result.get("succeeded")
        ),
        "selected_route": (
            routing.get("route")
            or routing.get("selected_route")
        ),
        "transaction_count": (
            transaction_count
        ),
        "fallback_used": bool(
            fallback.get("used")
        ),
        "fallback_provider": (
            fallback.get("provider")
        ),
        "error_code": error.get("code"),
        "error_type": (
            error.get("exception_type")
        ),
        "retryable": bool(
            error.get("retryable")
        ),
        "warnings": list(
            result.get("warnings")
            or []
        ),
    }

    with ATTEMPT_LOG_PATH.open(
        "a",
        encoding="utf-8",
    ) as handle:
        handle.write(
            json.dumps(
                record,
                ensure_ascii=False,
            )
        )

        handle.write("\n")