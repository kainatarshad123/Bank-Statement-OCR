from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RUSSIAN_PDF = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "russian"
    / "native"
    / "russian_long_statement.pdf"
)

OUTPUT_JSON = (
    PROJECT_ROOT
    / "development_artifacts"
    / "evaluation"
    / "russian_long_statement_test_actual.json"
)


def _run_russian_pipeline() -> dict:
    command = [
        sys.executable,
        "-m",
        "experiments.pipeline.generate_safe_statement_result",
        str(RUSSIAN_PDF),
        "--output",
        str(OUTPUT_JSON),
        "--currency",
        "RUB",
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
        "Russian long benchmark pipeline failed.\n\n"
        f"STDOUT:\n{completed.stdout}\n\n"
        f"STDERR:\n{completed.stderr}"
    )

    assert OUTPUT_JSON.exists()

    with OUTPUT_JSON.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_russian_native_long_statement_pipeline() -> None:
    result = _run_russian_pipeline()

    assert result["succeeded"] is True
    assert result["extraction_routing"]["route"] == "native_text"

    statement = result["result"]
    metadata = statement["metadata"]
    reconciliation = statement["reconciliation"]

    # Locale / metadata recognition
    assert metadata["bank_name"]["value"] == "Банк Север Тест"
    assert metadata["country_code"]["value"] == "Russia"
    assert metadata["languages"] == ["Russian"]
    assert metadata["currency"]["value"] == "RUB"

    # Statement period
    assert metadata["statement_start_date"]["value"] == "2026-07-01"
    assert metadata["statement_end_date"]["value"] == "2026-07-31"

    # Russian / European-style amount normalization
    assert metadata["opening_balance"]["value"] == "385000.00"
    assert metadata["closing_balance"]["value"] == "215550.00"

    # Transaction extraction
    assert statement["transaction_count"] == 36
    assert len(statement["transactions"]) == 36

    # Reconciliation
    assert reconciliation["opening_balance"] == "385000.00"
    assert reconciliation["closing_balance"] == "215550.00"
    assert reconciliation["calculated_closing_balance"] == "215550.00"
    assert reconciliation["balance_difference"] == "0.00"

    assert reconciliation["transaction_count"] == 36
    assert reconciliation["matched_balance_count"] == 36
    assert reconciliation["mismatched_balance_count"] == 0
    assert reconciliation["is_reconciled"] is True

    assert statement["is_reconciled"] is True


def test_russian_native_long_statement_has_no_balance_warnings() -> None:
    result = _run_russian_pipeline()

    warnings = result["result"]["warnings"]

    assert "opening_balance_missing" not in warnings
    assert "closing_balance_missing" not in warnings
    assert "opening_balance_empty" not in warnings
    assert "closing_balance_empty" not in warnings
    assert "statement_closing_balance_mismatch" not in warnings
    assert "previous_balance_unavailable_at_index_1" not in warnings