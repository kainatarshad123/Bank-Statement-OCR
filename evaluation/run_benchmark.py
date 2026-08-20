from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from statistics import mean
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from evaluation.compare_document import compare_document
from evaluation.compare_transactions import compare_transactions
from evaluation.run_pipeline_once import run_statement


EVALUATION_DIRECTORY = PROJECT_ROOT / "evaluation"
DATASET_DIRECTORY = EVALUATION_DIRECTORY / "datasets"
GROUND_TRUTH_DIRECTORY = EVALUATION_DIRECTORY / "ground_truth"
REPORT_DIRECTORY = EVALUATION_DIRECTORY / "reports"

SUPPORTED_EXTENSIONS = (
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".tif",
    ".tiff",
)


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(
        path.read_text(
            encoding="utf-8",
        )
    )

    if not isinstance(data, dict):
        raise ValueError(
            f"Expected JSON object in {path}"
        )

    return data


def save_json(
    path: Path,
    data: dict[str, Any],
) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def find_statement(
    dataset_directory: Path,
    ground_truth: dict[str, Any],
) -> Path | None:
    filename = ground_truth.get("filename")

    if filename:
        exact_path = (
            dataset_directory
            / str(filename)
        )

        if exact_path.is_file():
            return exact_path

    document_id = str(
        ground_truth.get("document_id")
        or ""
    ).strip()

    if not document_id:
        return None

    for extension in SUPPORTED_EXTENSIONS:
        candidate = (
            dataset_directory
            / f"{document_id}{extension}"
        )

        if candidate.is_file():
            return candidate

    return None


def average(
    values: list[float],
) -> float:
    if not values:
        return 0.0

    return round(
        mean(values),
        2,
    )


def percentage(
    numerator: int,
    denominator: int,
) -> float:
    if denominator <= 0:
        return 0.0

    return round(
        numerator / denominator * 100.0,
        2,
    )


def run_benchmark(
    *,
    split: str,
    reuse_existing: bool,
) -> dict[str, Any]:
    ground_truth_directory = (
        GROUND_TRUTH_DIRECTORY / split
    )

    dataset_directory = (
        DATASET_DIRECTORY / split
    )

    if not ground_truth_directory.is_dir():
        raise ValueError(
            "Ground-truth directory does not exist: "
            f"{ground_truth_directory}"
        )

    if not dataset_directory.is_dir():
        raise ValueError(
            "Dataset directory does not exist: "
            f"{dataset_directory}"
        )

    ground_truth_files = sorted(
        ground_truth_directory.glob("*.json")
    )

    if not ground_truth_files:
        raise ValueError(
            f"No ground-truth JSON files found for split: {split}"
        )

    document_rows: list[dict[str, Any]] = []

    transaction_precision_values: list[float] = []
    transaction_recall_values: list[float] = []
    transaction_f1_values: list[float] = []
    transaction_field_values: list[float] = []

    metadata_values: list[float] = []
    routing_values: list[float] = []
    reconciliation_values: list[float] = []

    total_expected_transactions = 0
    total_predicted_transactions = 0

    total_true_positives = 0
    total_false_positives = 0
    total_false_negatives = 0

    total_transaction_fields_correct = 0
    total_transaction_field_checks = 0

    total_metadata_correct = 0
    total_metadata_fields = 0

    total_reconciliation_correct = 0
    total_reconciliation_fields = 0

    total_routing_correct = 0

    successful_documents = 0
    failed_documents = 0

    for index, ground_truth_path in enumerate(
        ground_truth_files,
        start=1,
    ):
        ground_truth = load_json(
            ground_truth_path
        )

        document_id = str(
            ground_truth.get("document_id")
            or ground_truth_path.stem
        )

        statement_path = find_statement(
            dataset_directory,
            ground_truth,
        )

        print()
        print("=" * 70)
        print(
            f"[{index}/{len(ground_truth_files)}] "
            f"{document_id}"
        )
        print("=" * 70)

        if statement_path is None:
            print(
                "SKIPPED: statement file not found."
            )

            failed_documents += 1

            document_rows.append(
                {
                    "document_id": document_id,
                    "filename": ground_truth.get(
                        "filename"
                    ),
                    "country": ground_truth.get(
                        "country"
                    ),
                    "language": ground_truth.get(
                        "language"
                    ),
                    "document_type": ground_truth.get(
                        "document_type"
                    ),
                    "status": "dataset_file_missing",
                }
            )

            continue

        raw_result_path = (
            REPORT_DIRECTORY
            / f"{document_id}_raw_result.json"
        )

        try:
            if (
                reuse_existing
                and raw_result_path.is_file()
            ):
                print(
                    "Using existing raw result."
                )

                prediction = load_json(
                    raw_result_path
                )

            else:
                print(
                    f"Processing: {statement_path.name}"
                )

                prediction = run_statement(
                    statement_path
                )

                save_json(
                    raw_result_path,
                    prediction,
                )

            transaction_metrics = compare_transactions(
                ground_truth,
                prediction,
            )

            document_metrics = compare_document(
                ground_truth,
                prediction,
            )

        except Exception as exc:
            failed_documents += 1

            print(
                f"FAILED: "
                f"{type(exc).__name__}: {exc}"
            )

            document_rows.append(
                {
                    "document_id": document_id,
                    "filename": statement_path.name,
                    "country": ground_truth.get(
                        "country"
                    ),
                    "language": ground_truth.get(
                        "language"
                    ),
                    "document_type": ground_truth.get(
                        "document_type"
                    ),
                    "status": "failed",
                    "error": (
                        f"{type(exc).__name__}: "
                        f"{exc}"
                    ),
                }
            )

            continue

        successful_documents += 1

        transaction_precision = float(
            transaction_metrics[
                "transaction_precision"
            ]
        )

        transaction_recall = float(
            transaction_metrics[
                "transaction_recall"
            ]
        )

        transaction_f1 = float(
            transaction_metrics[
                "transaction_f1"
            ]
        )

        transaction_field_accuracy = float(
            transaction_metrics[
                "overall_field_accuracy"
            ]
        )

        metadata_accuracy = float(
            document_metrics[
                "metadata"
            ][
                "accuracy"
            ]
        )

        routing_accuracy = float(
            document_metrics[
                "routing"
            ][
                "accuracy"
            ]
        )

        reconciliation_accuracy = float(
            document_metrics[
                "reconciliation"
            ][
                "accuracy"
            ]
        )

        transaction_precision_values.append(
            transaction_precision
        )

        transaction_recall_values.append(
            transaction_recall
        )

        transaction_f1_values.append(
            transaction_f1
        )

        transaction_field_values.append(
            transaction_field_accuracy
        )

        metadata_values.append(
            metadata_accuracy
        )

        routing_values.append(
            routing_accuracy
        )

        reconciliation_values.append(
            reconciliation_accuracy
        )

        total_expected_transactions += int(
            transaction_metrics[
                "expected_transaction_count"
            ]
        )

        total_predicted_transactions += int(
            transaction_metrics[
                "predicted_transaction_count"
            ]
        )

        total_true_positives += int(
            transaction_metrics[
                "true_positives"
            ]
        )

        total_false_positives += int(
            transaction_metrics[
                "false_positives"
            ]
        )

        total_false_negatives += int(
            transaction_metrics[
                "false_negatives"
            ]
        )

        for match in transaction_metrics.get(
            "matches",
            [],
        ):
            fields = match.get(
                "field_results",
                {},
            )

            if not isinstance(fields, dict):
                continue

            total_transaction_fields_correct += sum(
                1
                for correct in fields.values()
                if correct
            )

            total_transaction_field_checks += len(
                fields
            )

        metadata_result = document_metrics[
            "metadata"
        ]

        total_metadata_correct += int(
            metadata_result[
                "correct_fields"
            ]
        )

        total_metadata_fields += int(
            metadata_result[
                "total_fields"
            ]
        )

        reconciliation_result = (
            document_metrics[
                "reconciliation"
            ]
        )

        total_reconciliation_correct += int(
            reconciliation_result[
                "correct_fields"
            ]
        )

        total_reconciliation_fields += int(
            reconciliation_result[
                "total_fields"
            ]
        )

        if document_metrics[
            "routing"
        ][
            "correct"
        ]:
            total_routing_correct += 1

        document_rows.append(
            {
                "document_id": document_id,
                "filename": statement_path.name,
                "country": ground_truth.get(
                    "country"
                ),
                "language": ground_truth.get(
                    "language"
                ),
                "document_type": ground_truth.get(
                    "document_type"
                ),
                "status": "scored",
                "processing_status": (
                    prediction.get("result")
                    or {}
                ).get(
                    "processing_status"
                ),
                "expected_transactions": (
                    transaction_metrics[
                        "expected_transaction_count"
                    ]
                ),
                "predicted_transactions": (
                    transaction_metrics[
                        "predicted_transaction_count"
                    ]
                ),
                "true_positives": (
                    transaction_metrics[
                        "true_positives"
                    ]
                ),
                "false_positives": (
                    transaction_metrics[
                        "false_positives"
                    ]
                ),
                "false_negatives": (
                    transaction_metrics[
                        "false_negatives"
                    ]
                ),
                "transaction_precision": (
                    transaction_precision
                ),
                "transaction_recall": (
                    transaction_recall
                ),
                "transaction_f1": (
                    transaction_f1
                ),
                "transaction_field_accuracy": (
                    transaction_field_accuracy
                ),
                "metadata_accuracy": (
                    metadata_accuracy
                ),
                "routing_accuracy": (
                    routing_accuracy
                ),
                "reconciliation_accuracy": (
                    reconciliation_accuracy
                ),
            }
        )

        save_json(
            REPORT_DIRECTORY
            / f"{document_id}_transaction_metrics.json",
            transaction_metrics,
        )

        save_json(
            REPORT_DIRECTORY
            / f"{document_id}_document_metrics.json",
            document_metrics,
        )

        print(
            f"Transaction F1:    "
            f"{transaction_f1:.2f}%"
        )

        print(
            f"Field accuracy:    "
            f"{transaction_field_accuracy:.2f}%"
        )

        print(
            f"Metadata accuracy: "
            f"{metadata_accuracy:.2f}%"
        )

        print(
            f"Routing accuracy:  "
            f"{routing_accuracy:.2f}%"
        )

        print(
            f"Reconciliation:    "
            f"{reconciliation_accuracy:.2f}%"
        )

    micro_precision = (
        total_true_positives
        / total_predicted_transactions
        if total_predicted_transactions
        else 0.0
    )

    micro_recall = (
        total_true_positives
        / total_expected_transactions
        if total_expected_transactions
        else 0.0
    )

    if micro_precision + micro_recall:
        micro_f1 = (
            2
            * micro_precision
            * micro_recall
            / (
                micro_precision
                + micro_recall
            )
        )
    else:
        micro_f1 = 0.0

    summary = {
        "split": split,
        "documents_total": len(
            ground_truth_files
        ),
        "documents_scored": (
            successful_documents
        ),
        "documents_failed_or_missing": (
            failed_documents
        ),
        "transaction_counts": {
            "expected": (
                total_expected_transactions
            ),
            "predicted": (
                total_predicted_transactions
            ),
            "true_positives": (
                total_true_positives
            ),
            "false_positives": (
                total_false_positives
            ),
            "false_negatives": (
                total_false_negatives
            ),
        },
        "micro_metrics": {
            "transaction_precision": round(
                micro_precision * 100.0,
                2,
            ),
            "transaction_recall": round(
                micro_recall * 100.0,
                2,
            ),
            "transaction_f1": round(
                micro_f1 * 100.0,
                2,
            ),
            "transaction_field_accuracy": (
                percentage(
                    total_transaction_fields_correct,
                    total_transaction_field_checks,
                )
            ),
            "metadata_accuracy": percentage(
                total_metadata_correct,
                total_metadata_fields,
            ),
            "routing_accuracy": percentage(
                total_routing_correct,
                successful_documents,
            ),
            "reconciliation_accuracy": (
                percentage(
                    total_reconciliation_correct,
                    total_reconciliation_fields,
                )
            ),
        },
        "macro_metrics": {
            "transaction_precision": average(
                transaction_precision_values
            ),
            "transaction_recall": average(
                transaction_recall_values
            ),
            "transaction_f1": average(
                transaction_f1_values
            ),
            "transaction_field_accuracy": (
                average(
                    transaction_field_values
                )
            ),
            "metadata_accuracy": average(
                metadata_values
            ),
            "routing_accuracy": average(
                routing_values
            ),
            "reconciliation_accuracy": (
                average(
                    reconciliation_values
                )
            ),
        },
        "documents": document_rows,
    }

    return summary


def write_csv(
    path: Path,
    rows: list[dict[str, Any]],
) -> None:
    if not rows:
        return

    fieldnames: list[str] = []

    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    with path.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run Recon benchmark over one "
            "evaluation dataset split."
        )
    )

    parser.add_argument(
        "--split",
        choices=(
            "development",
            "validation",
            "final_test",
        ),
        default="development",
    )

    parser.add_argument(
        "--reuse-existing",
        action="store_true",
        help=(
            "Reuse existing raw-result JSON "
            "files instead of rerunning Recon."
        ),
    )

    args = parser.parse_args()

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    summary = run_benchmark(
        split=args.split,
        reuse_existing=args.reuse_existing,
    )

    json_path = (
        REPORT_DIRECTORY
        / f"{args.split}_benchmark_summary.json"
    )

    csv_path = (
        REPORT_DIRECTORY
        / f"{args.split}_document_results.csv"
    )

    save_json(
        json_path,
        summary,
    )

    write_csv(
        csv_path,
        summary["documents"],
    )

    micro = summary["micro_metrics"]
    macro = summary["macro_metrics"]

    print()
    print("=" * 70)
    print(
        f"RECON — {args.split.upper()} BENCHMARK"
    )
    print("=" * 70)

    print(
        f"Documents:             "
        f"{summary['documents_scored']}"
        f"/{summary['documents_total']}"
    )

    print(
        f"Expected transactions: "
        f"{summary['transaction_counts']['expected']}"
    )

    print(
        f"Predicted transactions:"
        f" {summary['transaction_counts']['predicted']}"
    )

    print()
    print("MICRO METRICS")
    print("-" * 70)

    print(
        f"Transaction Precision: "
        f"{micro['transaction_precision']:.2f}%"
    )

    print(
        f"Transaction Recall:    "
        f"{micro['transaction_recall']:.2f}%"
    )

    print(
        f"Transaction F1:        "
        f"{micro['transaction_f1']:.2f}%"
    )

    print(
        f"Field Accuracy:        "
        f"{micro['transaction_field_accuracy']:.2f}%"
    )

    print(
        f"Metadata Accuracy:     "
        f"{micro['metadata_accuracy']:.2f}%"
    )

    print(
        f"Routing Accuracy:      "
        f"{micro['routing_accuracy']:.2f}%"
    )

    print(
        f"Reconciliation:        "
        f"{micro['reconciliation_accuracy']:.2f}%"
    )

    print()
    print("MACRO METRICS")
    print("-" * 70)

    print(
        f"Transaction F1:        "
        f"{macro['transaction_f1']:.2f}%"
    )

    print(
        f"Field Accuracy:        "
        f"{macro['transaction_field_accuracy']:.2f}%"
    )

    print(
        f"Metadata Accuracy:     "
        f"{macro['metadata_accuracy']:.2f}%"
    )

    print(
        f"Routing Accuracy:      "
        f"{macro['routing_accuracy']:.2f}%"
    )

    print(
        f"Reconciliation:        "
        f"{macro['reconciliation_accuracy']:.2f}%"
    )

    print("-" * 70)

    print(
        f"JSON report:           {json_path}"
    )

    print(
        f"CSV report:            {csv_path}"
    )

    print("=" * 70)


if __name__ == "__main__":
    main()