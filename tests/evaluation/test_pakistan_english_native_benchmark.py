from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PAKISTAN_ENGLISH_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "pakistan"
    / "native"
    / "pakistan_english_long_statement.pdf"
)

OUTPUT_JSON = (
    PROJECT_ROOT
    / "development_artifacts"
    / "evaluation"
    / "pakistan_english_long_statement_test_actual.json"
)


def _run_pakistan_english_pipeline() -> dict:
    command = [
        sys.executable,
        "-m",
        "experiments.pipeline.generate_safe_statement_result",
        str(PAKISTAN_ENGLISH_PDF),
        "--output",
        str(OUTPUT_JSON),
        "--currency",
        "PKR",
        "--date-order",
        "DMY",
    ]

    completed = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, (
        "Pakistan-English benchmark pipeline failed.\n\n"
        f"STDOUT:\n{completed.stdout}\n\n"
        f"STDERR:\n{completed.stderr}"
    )

    assert OUTPUT_JSON.exists()

    with OUTPUT_JSON.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_pakistan_english_native_statement_pipeline() -> None:
    result = _run_pakistan_english_pipeline()

    assert result["succeeded"] is True
    assert result["extraction_routing"]["route"] == "native_text"

    statement = result["result"]
    metadata = statement["metadata"]
    reconciliation = statement["reconciliation"]

    # Bank / locale recognition
    assert metadata["bank_name"]["value"] == "Crescent Test Bank Pakistan"
    assert metadata["country_code"]["value"] == "PK"
    assert metadata["currency"]["value"] == "PKR"

    # Pakistan-English is still English, not a separate language.
    assert metadata["languages"] in (["en"], ["English"])

    # Statement period
    assert metadata["statement_start_date"]["value"] == "2026-07-01"
    assert metadata["statement_end_date"]["value"] == "2026-07-31"

    # Balance normalization
    assert metadata["opening_balance"]["value"] == "845000.00"
    assert metadata["closing_balance"]["value"] == "523450.00"

    # Transaction extraction
    assert statement["transaction_count"] == 44
    assert len(statement["transactions"]) == 44

    # Reconciliation
    assert reconciliation["opening_balance"] == "845000.00"
    assert reconciliation["closing_balance"] == "523450.00"
    assert reconciliation["calculated_closing_balance"] == "523450.00"
    assert reconciliation["balance_difference"] == "0.00"

    assert reconciliation["transaction_count"] == 44
    assert reconciliation["matched_balance_count"] == 44
    assert reconciliation["mismatched_balance_count"] == 0
    assert reconciliation["is_reconciled"] is True

    assert statement["is_reconciled"] is True


def test_pakistan_english_native_statement_has_no_balance_warnings() -> None:
    result = _run_pakistan_english_pipeline()

    warnings = result["result"]["warnings"]

    assert "opening_balance_missing" not in warnings
    assert "closing_balance_missing" not in warnings
    assert "opening_balance_empty" not in warnings
    assert "closing_balance_empty" not in warnings
    assert "statement_closing_balance_mismatch" not in warnings
    assert "previous_balance_unavailable_at_index_1" not in warnings