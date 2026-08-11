from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from evaluation_tools.evaluation_report import (
    write_comparison_csv,
    write_summary_json,
    write_text_report,
)
from evaluation_tools.statement_evaluator import evaluate_statement


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = (
    PROJECT_ROOT
    / "development_artifacts"
    / "evaluation"
    / "statement_reports"
)


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError(
            f"Expected a JSON object in {path}, "
            f"received {type(data).__name__}"
        )

    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate one StatementFlow processing result "
            "against one ground-truth annotation."
        )
    )

    parser.add_argument(
        "--expected",
        required=True,
        type=Path,
        help="Path to the ground-truth annotation JSON.",
    )
    parser.add_argument(
        "--actual",
        required=True,
        type=Path,
        help="Path to the processing-result JSON.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory where evaluation reports are written.",
    )

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    expected_path = args.expected.resolve()
    actual_path = args.actual.resolve()
    output_dir = args.output_dir.resolve()

    if not expected_path.exists():
        print(
            f"Expected annotation not found: {expected_path}",
            file=sys.stderr,
        )
        return 1

    if not actual_path.exists():
        print(
            f"Actual processing result not found: {actual_path}",
            file=sys.stderr,
        )
        return 1

    expected = load_json(expected_path)
    actual = load_json(actual_path)

    document_id = str(
        expected.get("document_id")
        or expected_path.stem
    )

    evaluation = evaluate_statement(
        expected,
        actual,
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    comparison_path = (
        output_dir
        / f"{document_id}-comparisons.csv"
    )
    summary_path = (
        output_dir
        / f"{document_id}-summary.json"
    )
    report_path = (
        output_dir
        / f"{document_id}-report.txt"
    )

    write_comparison_csv(
        evaluation,
        comparison_path,
    )
    write_summary_json(
        document_id,
        evaluation,
        summary_path,
    )
    write_text_report(
        document_id,
        evaluation,
        report_path,
    )

    print(f"Document ID: {document_id}")
    print(
        "Document accuracy: "
        f"{evaluation.document_summary.overall_accuracy:.4f}"
    )
    print(
        "Transaction accuracy: "
        f"{evaluation.transaction_summary.overall_accuracy:.4f}"
    )
    print(
        "Transaction count difference: "
        f"{evaluation.transaction_count_difference}"
    )
    print(f"Created: {comparison_path}")
    print(f"Created: {summary_path}")
    print(f"Created: {report_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
