from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from evaluation_tools.statement_evaluator import StatementEvaluation


def write_comparison_csv(
    evaluation: StatementEvaluation,
    output_path: Path,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    comparisons = [
        *evaluation.document_comparisons,
        *evaluation.transaction_comparisons,
    ]

    with output_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "field_name",
                "expected",
                "actual",
                "matched",
                "score",
                "reason",
            ],
        )
        writer.writeheader()

        for comparison in comparisons:
            writer.writerow(
                {
                    "field_name": comparison.field_name,
                    "expected": comparison.expected,
                    "actual": comparison.actual,
                    "matched": comparison.matched,
                    "score": comparison.score,
                    "reason": comparison.reason,
                }
            )


def build_summary_payload(
    document_id: str,
    evaluation: StatementEvaluation,
) -> dict[str, Any]:
    return {
        "document_id": document_id,
        "document_metrics": {
            "total_comparisons": (
                evaluation.document_summary.total_comparisons
            ),
            "total_matches": (
                evaluation.document_summary.total_matches
            ),
            "overall_accuracy": (
                evaluation.document_summary.overall_accuracy
            ),
            "field_metrics": [
                asdict(metric)
                for metric in (
                    evaluation.document_summary.field_metrics
                )
            ],
        },
        "transaction_metrics": {
            "total_comparisons": (
                evaluation.transaction_summary.total_comparisons
            ),
            "total_matches": (
                evaluation.transaction_summary.total_matches
            ),
            "overall_accuracy": (
                evaluation.transaction_summary.overall_accuracy
            ),
            "field_metrics": [
                asdict(metric)
                for metric in (
                    evaluation.transaction_summary.field_metrics
                )
            ],
        },
        "transaction_counts": {
            "expected": evaluation.expected_transaction_count,
            "actual": evaluation.actual_transaction_count,
            "difference": (
                evaluation.transaction_count_difference
            ),
        },
    }


def write_summary_json(
    document_id: str,
    evaluation: StatementEvaluation,
    output_path: Path,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = build_summary_payload(
        document_id,
        evaluation,
    )

    output_path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def write_text_report(
    document_id: str,
    evaluation: StatementEvaluation,
    output_path: Path,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    document_accuracy = (
        evaluation.document_summary.overall_accuracy
    )
    transaction_accuracy = (
        evaluation.transaction_summary.overall_accuracy
    )

    lines = [
        "StatementFlow Evaluation Report",
        "===============================",
        "",
        f"Document ID: {document_id}",
        "",
        "Document-level metrics",
        "----------------------",
        (
            "Comparisons: "
            f"{evaluation.document_summary.total_comparisons}"
        ),
        (
            "Matches: "
            f"{evaluation.document_summary.total_matches}"
        ),
        f"Accuracy: {document_accuracy:.4f}",
        "",
        "Transaction-level metrics",
        "-------------------------",
        (
            "Comparisons: "
            f"{evaluation.transaction_summary.total_comparisons}"
        ),
        (
            "Matches: "
            f"{evaluation.transaction_summary.total_matches}"
        ),
        f"Accuracy: {transaction_accuracy:.4f}",
        "",
        "Transaction counts",
        "------------------",
        (
            "Expected: "
            f"{evaluation.expected_transaction_count}"
        ),
        (
            "Actual: "
            f"{evaluation.actual_transaction_count}"
        ),
        (
            "Difference: "
            f"{evaluation.transaction_count_difference}"
        ),
        "",
        "Mismatched fields",
        "-----------------",
    ]

    mismatches = [
        comparison
        for comparison in (
            *evaluation.document_comparisons,
            *evaluation.transaction_comparisons,
        )
        if not comparison.matched
    ]

    if not mismatches:
        lines.append("None")
    else:
        for comparison in mismatches:
            lines.append(
                (
                    f"- {comparison.field_name}: "
                    f"expected={comparison.expected!r}, "
                    f"actual={comparison.actual!r}, "
                    f"reason={comparison.reason}"
                )
            )

    output_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
