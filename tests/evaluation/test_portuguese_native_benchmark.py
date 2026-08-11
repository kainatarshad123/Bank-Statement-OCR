from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PORTUGUESE_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "portuguese"
    / "native"
    / "portuguese_long_statement.pdf"
)

OUTPUT_JSON = (
    PROJECT_ROOT
    / "development_artifacts"
    / "evaluation"
    / "portuguese_long_statement_test_actual.json"
)


def _run_portuguese_pipeline() -> dict:
    command = [
        sys.executable,
        "-m",
        "experiments.pipeline.generate_safe_statement_result",
        str(PORTUGUESE_PDF),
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
        "Portuguese benchmark pipeline failed.\n\n"
        f"STDOUT:\n{completed.stdout}\n\n"
        f"STDERR:\n{completed.stderr}"
    )

    assert OUTPUT_JSON.exists()

    with OUTPUT_JSON.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_portuguese_native_statement_pipeline() -> None:
    result = _run_portuguese_pipeline()

    assert result["succeeded"] is True
    assert result["extraction_routing"]["route"] == "native_text"

    statement = result["result"]
    metadata = statement["metadata"]
    reconciliation = statement["reconciliation"]

    # Bank / locale recognition
    assert metadata["bank_name"]["value"] == "Banco Atlântico de Teste"
    assert metadata["country_code"]["value"] == "Portugal"
    assert metadata["languages"] == ["Portuguese"]
    assert metadata["currency"]["value"] == "EUR"

    # Statement period
    assert metadata["statement_start_date"]["value"] == "2026-07-01"
    assert metadata["statement_end_date"]["value"] == "2026-07-31"

    # Portuguese / European amount normalization
    assert metadata["opening_balance"]["value"] == "10980.40"
    assert metadata["closing_balance"]["value"] == "5671.77"

    # Transaction extraction
    assert statement["transaction_count"] == 38
    assert len(statement["transactions"]) == 38

    # Reconciliation
    assert reconciliation["opening_balance"] == "10980.40"
    assert reconciliation["closing_balance"] == "5671.77"
    assert reconciliation["calculated_closing_balance"] == "5671.77"
    assert reconciliation["balance_difference"] == "0.00"

    assert reconciliation["transaction_count"] == 38
    assert reconciliation["matched_balance_count"] == 38
    assert reconciliation["mismatched_balance_count"] == 0
    assert reconciliation["is_reconciled"] is True

    assert statement["is_reconciled"] is True


def test_portuguese_native_statement_has_no_balance_warnings() -> None:
    result = _run_portuguese_pipeline()

    warnings = result["result"]["warnings"]

    assert "opening_balance_missing" not in warnings
    assert "closing_balance_missing" not in warnings
    assert "opening_balance_empty" not in warnings
    assert "closing_balance_empty" not in warnings
    assert "statement_closing_balance_mismatch" not in warnings
    assert "previous_balance_unavailable_at_index_1" not in warnings
