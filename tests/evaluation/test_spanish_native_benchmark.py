from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SPANISH_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "spanish"
    / "native"
    / "spanish_long_statement.pdf"
)

OUTPUT_JSON = (
    PROJECT_ROOT
    / "development_artifacts"
    / "evaluation"
    / "spanish_long_statement_test_actual.json"
)


def _run_spanish_pipeline() -> dict:
    command = [
        sys.executable,
        "-m",
        "experiments.pipeline.generate_safe_statement_result",
        str(SPANISH_PDF),
        "--output",
        str(OUTPUT_JSON),
        "--currency",
        "EUR",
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
        "Spanish benchmark pipeline failed.\n\n"
        f"STDOUT:\n{completed.stdout}\n\n"
        f"STDERR:\n{completed.stderr}"
    )

    assert OUTPUT_JSON.exists()

    with OUTPUT_JSON.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_spanish_native_statement_pipeline() -> None:
    result = _run_spanish_pipeline()

    assert result["succeeded"] is True
    assert result["extraction_routing"]["route"] == "native_text"

    statement = result["result"]
    metadata = statement["metadata"]
    reconciliation = statement["reconciliation"]

    # Bank / locale recognition
    assert metadata["bank_name"]["value"] == "Banco Horizonte Demo"
    assert metadata["country_code"]["value"] == "Spain"
    assert metadata["languages"] == ["Spanish"]
    assert metadata["currency"]["value"] == "EUR"

    # Statement period
    assert metadata["statement_start_date"]["value"] == "2026-07-01"
    assert metadata["statement_end_date"]["value"] == "2026-07-31"

    # Spanish / European amount normalization
    assert metadata["opening_balance"]["value"] == "9725.60"
    assert metadata["closing_balance"]["value"] == "5255.22"

    # Transaction extraction
    assert statement["transaction_count"] == 40
    assert len(statement["transactions"]) == 40

    # Reconciliation
    assert reconciliation["opening_balance"] == "9725.60"
    assert reconciliation["closing_balance"] == "5255.22"
    assert reconciliation["calculated_closing_balance"] == "5255.22"
    assert reconciliation["balance_difference"] == "0.00"

    assert reconciliation["transaction_count"] == 40
    assert reconciliation["matched_balance_count"] == 40
    assert reconciliation["mismatched_balance_count"] == 0
    assert reconciliation["is_reconciled"] is True

    assert statement["is_reconciled"] is True


def test_spanish_native_statement_has_no_balance_warnings() -> None:
    result = _run_spanish_pipeline()

    warnings = result["result"]["warnings"]

    assert "opening_balance_missing" not in warnings
    assert "closing_balance_missing" not in warnings
    assert "opening_balance_empty" not in warnings
    assert "closing_balance_empty" not in warnings
    assert "statement_closing_balance_mismatch" not in warnings
    assert "previous_balance_unavailable_at_index_1" not in warnings