from __future__ import annotations

import argparse
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any


MATCH_THRESHOLD = 0.60


def normalize_text(value: Any) -> str:
    if value is None:
        return ""

    text = unicodedata.normalize(
        "NFKC",
        str(value),
    ).casefold()

    text = re.sub(
        r"[\W_]+",
        " ",
        text,
        flags=re.UNICODE,
    )

    return " ".join(text.split())


def normalize_decimal(
    value: Any,
) -> Decimal | None:
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    text = text.replace(",", "")

    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def normalize_currency(
    value: Any,
) -> str | None:
    if value is None:
        return None

    text = str(value).strip().upper()

    return text or None


def normalize_page_number(
    value: Any,
) -> int | None:
    if value is None:
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def predicted_page_number(
    transaction: dict[str, Any],
) -> int | None:
    source = transaction.get("source")

    if isinstance(source, dict):
        return normalize_page_number(
            source.get("page_number")
        )

    return normalize_page_number(
        transaction.get("page_number")
    )


def expected_page_numbers(
    expected: dict[str, Any],
) -> set[int]:
    """
    Return every source page that is valid for one
    verified ground-truth transaction.

    ``page_number`` remains the canonical source page.

    ``acceptable_page_numbers`` may additionally be
    supplied when the original document contains
    verified duplicate copies of the same transaction.
    """

    pages: set[int] = set()

    canonical = normalize_page_number(
        expected.get("page_number")
    )

    if canonical is not None:
        pages.add(canonical)

    alternatives = expected.get(
        "acceptable_page_numbers"
    )

    if isinstance(
        alternatives,
        (list, tuple, set),
    ):
        for value in alternatives:
            normalized = normalize_page_number(
                value
            )

            if normalized is not None:
                pages.add(normalized)

    return pages


def page_number_matches(
    expected: dict[str, Any],
    predicted: dict[str, Any],
) -> bool:
    """
    Compare source grounding while allowing only
    explicitly verified duplicate source pages.
    """

    expected_pages = expected_page_numbers(
        expected
    )

    predicted_page = predicted_page_number(
        predicted
    )

    if not expected_pages:
        return predicted_page is None

    return predicted_page in expected_pages


def description_similarity(
    expected: Any,
    predicted: Any,
) -> float:
    expected_text = normalize_text(expected)
    predicted_text = normalize_text(predicted)

    if not expected_text and not predicted_text:
        return 1.0

    if not expected_text or not predicted_text:
        return 0.0

    return SequenceMatcher(
        None,
        expected_text,
        predicted_text,
    ).ratio()


def decimal_equal(
    expected: Any,
    predicted: Any,
) -> bool:
    return (
        normalize_decimal(expected)
        == normalize_decimal(predicted)
    )


def transaction_match_score(
    expected: dict[str, Any],
    predicted: dict[str, Any],
) -> float:
    """
    Score how likely two rows represent the same transaction.

    Matching does not depend on transaction index because extraction
    systems can occasionally miss or insert rows.

    Weights:
        date             25%
        debit/credit     25%
        balance          20%
        description      20%
        currency          5%
        source page       5%
    """

    score = 0.0

    expected_date = str(
        expected.get("transaction_date") or ""
    ).strip()

    predicted_date = str(
        predicted.get("transaction_date") or ""
    ).strip()

    if (
        expected_date
        and predicted_date
        and expected_date == predicted_date
    ):
        score += 0.25

    if (
        decimal_equal(
            expected.get("debit"),
            predicted.get("debit"),
        )
        and decimal_equal(
            expected.get("credit"),
            predicted.get("credit"),
        )
    ):
        score += 0.25

    if decimal_equal(
        expected.get("balance"),
        predicted.get("balance"),
    ):
        score += 0.20

    score += (
        description_similarity(
            expected.get("description"),
            predicted.get("description"),
        )
        * 0.20
    )

    if (
        normalize_currency(
            expected.get("currency")
        )
        == normalize_currency(
            predicted.get("currency")
        )
    ):
        score += 0.05

    if page_number_matches(
        expected,
        predicted,
    ):
        score += 0.05

    return score


def match_transactions(
    expected_transactions: list[dict[str, Any]],
    predicted_transactions: list[dict[str, Any]],
) -> list[tuple[int, int, float]]:
    """
    Perform one-to-one greedy transaction matching.

    All candidate pairs are scored first. Highest-confidence matches
    are accepted first while preventing either row from being reused.
    """

    candidates: list[
        tuple[float, int, int]
    ] = []

    for expected_index, expected in enumerate(
        expected_transactions
    ):
        for predicted_index, predicted in enumerate(
            predicted_transactions
        ):
            score = transaction_match_score(
                expected,
                predicted,
            )

            if score >= MATCH_THRESHOLD:
                candidates.append(
                    (
                        score,
                        expected_index,
                        predicted_index,
                    )
                )

    candidates.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    used_expected: set[int] = set()
    used_predicted: set[int] = set()

    matches: list[
        tuple[int, int, float]
    ] = []

    for (
        score,
        expected_index,
        predicted_index,
    ) in candidates:
        if expected_index in used_expected:
            continue

        if predicted_index in used_predicted:
            continue

        used_expected.add(
            expected_index
        )
        used_predicted.add(
            predicted_index
        )

        matches.append(
            (
                expected_index,
                predicted_index,
                score,
            )
        )

    matches.sort(
        key=lambda item: item[0]
    )

    return matches


def safe_percentage(
    numerator: int,
    denominator: int,
) -> float:
    if denominator == 0:
        return 0.0

    return (
        numerator
        / denominator
        * 100.0
    )


def calculate_f1(
    precision: float,
    recall: float,
) -> float:
    if precision + recall == 0:
        return 0.0

    return (
        2
        * precision
        * recall
        / (precision + recall)
    )


def exact_text_equal(
    expected: Any,
    predicted: Any,
) -> bool:
    return (
        normalize_text(expected)
        == normalize_text(predicted)
    )


def field_results(
    expected: dict[str, Any],
    predicted: dict[str, Any],
) -> dict[str, bool]:
    expected_date = str(
        expected.get("transaction_date") or ""
    ).strip()

    predicted_date = str(
        predicted.get("transaction_date") or ""
    ).strip()

    return {
        "transaction_date": (
            expected_date
            == predicted_date
        ),
        "description": exact_text_equal(
            expected.get("description"),
            predicted.get("description"),
        ),
        "debit": decimal_equal(
            expected.get("debit"),
            predicted.get("debit"),
        ),
        "credit": decimal_equal(
            expected.get("credit"),
            predicted.get("credit"),
        ),
        "balance": decimal_equal(
            expected.get("balance"),
            predicted.get("balance"),
        ),
        "currency": (
            normalize_currency(
                expected.get("currency")
            )
            == normalize_currency(
                predicted.get("currency")
            )
        ),
        "page_number": page_number_matches(
            expected,
            predicted,
        ),
    }


def compare_transactions(
    ground_truth: dict[str, Any],
    prediction: dict[str, Any],
) -> dict[str, Any]:
    expected_transactions = (
        ground_truth.get("transactions")
        or []
    )

    prediction_result = (
        prediction.get("result")
        or {}
    )

    predicted_transactions = (
        prediction_result.get("transactions")
        or []
    )

    if not isinstance(
        expected_transactions,
        list,
    ):
        raise ValueError(
            "Ground truth transactions must be a list."
        )

    if not isinstance(
        predicted_transactions,
        list,
    ):
        raise ValueError(
            "Prediction transactions must be a list."
        )

    matches = match_transactions(
        expected_transactions,
        predicted_transactions,
    )

    true_positives = len(matches)

    false_positives = (
        len(predicted_transactions)
        - true_positives
    )

    false_negatives = (
        len(expected_transactions)
        - true_positives
    )

    precision = (
        true_positives
        / len(predicted_transactions)
        if predicted_transactions
        else 0.0
    )

    recall = (
        true_positives
        / len(expected_transactions)
        if expected_transactions
        else 0.0
    )

    f1 = calculate_f1(
        precision,
        recall,
    )

    field_names = [
        "transaction_date",
        "description",
        "debit",
        "credit",
        "balance",
        "currency",
        "page_number",
    ]

    field_correct = {
        field_name: 0
        for field_name in field_names
    }

    detailed_matches: list[
        dict[str, Any]
    ] = []

    description_similarity_total = 0.0

    for (
        expected_index,
        predicted_index,
        score,
    ) in matches:
        expected = expected_transactions[
            expected_index
        ]

        predicted = predicted_transactions[
            predicted_index
        ]

        fields = field_results(
            expected,
            predicted,
        )

        for field_name, correct in fields.items():
            if correct:
                field_correct[
                    field_name
                ] += 1

        description_score = (
            description_similarity(
                expected.get("description"),
                predicted.get("description"),
            )
        )

        description_similarity_total += (
            description_score
        )

        detailed_matches.append(
            {
                "expected_index": (
                    expected_index + 1
                ),
                "predicted_index": (
                    predicted_index + 1
                ),
                "match_score": round(
                    score,
                    4,
                ),
                "description_similarity": round(
                    description_score,
                    4,
                ),
                "field_results": fields,
            }
        )

    field_accuracy = {
        field_name: round(
            safe_percentage(
                correct_count,
                true_positives,
            ),
            2,
        )
        for (
            field_name,
            correct_count,
        ) in field_correct.items()
    }

    total_field_checks = (
        true_positives
        * len(field_names)
    )

    total_correct_fields = sum(
        field_correct.values()
    )

    overall_field_accuracy = round(
        safe_percentage(
            total_correct_fields,
            total_field_checks,
        ),
        2,
    )

    average_description_similarity = (
        description_similarity_total
        / true_positives
        if true_positives
        else 0.0
    )

    matched_expected = {
        item[0]
        for item in matches
    }

    matched_predicted = {
        item[1]
        for item in matches
    }

    missed_transactions = [
        index + 1
        for index in range(
            len(expected_transactions)
        )
        if index not in matched_expected
    ]

    extra_transactions = [
        index + 1
        for index in range(
            len(predicted_transactions)
        )
        if index not in matched_predicted
    ]

    return {
        "document_id": ground_truth.get(
            "document_id"
        ),
        "filename": ground_truth.get(
            "filename"
        ),
        "expected_transaction_count": len(
            expected_transactions
        ),
        "predicted_transaction_count": len(
            predicted_transactions
        ),
        "matched_transaction_count": (
            true_positives
        ),
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "transaction_precision": round(
            precision * 100.0,
            2,
        ),
        "transaction_recall": round(
            recall * 100.0,
            2,
        ),
        "transaction_f1": round(
            f1 * 100.0,
            2,
        ),
        "field_accuracy": field_accuracy,
        "overall_field_accuracy": (
            overall_field_accuracy
        ),
        "average_description_similarity": round(
            average_description_similarity
            * 100.0,
            2,
        ),
        "missed_transactions": (
            missed_transactions
        ),
        "extra_transactions": (
            extra_transactions
        ),
        "matches": detailed_matches,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare Recon transaction output against "
            "manually verified ground truth."
        )
    )

    parser.add_argument(
        "ground_truth",
        type=Path,
        help="Ground-truth JSON file.",
    )

    parser.add_argument(
        "prediction",
        type=Path,
        help="Recon raw-result JSON file.",
    )

    args = parser.parse_args()

    ground_truth_path = (
        args.ground_truth.resolve()
    )

    prediction_path = (
        args.prediction.resolve()
    )

    if not ground_truth_path.is_file():
        raise SystemExit(
            f"Ground truth does not exist: "
            f"{ground_truth_path}"
        )

    if not prediction_path.is_file():
        raise SystemExit(
            f"Prediction does not exist: "
            f"{prediction_path}"
        )

    ground_truth = json.loads(
        ground_truth_path.read_text(
            encoding="utf-8"
        )
    )

    prediction = json.loads(
        prediction_path.read_text(
            encoding="utf-8"
        )
    )

    result = compare_transactions(
        ground_truth,
        prediction,
    )

    reports_directory = (
        Path(__file__).resolve().parent
        / "reports"
    )

    reports_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    document_id = (
        result.get("document_id")
        or ground_truth_path.stem
    )

    output_path = (
        reports_directory
        / f"{document_id}_transaction_metrics.json"
    )

    output_path.write_text(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print()
    print("=" * 60)
    print("RECON — TRANSACTION EVALUATION")
    print("=" * 60)

    print(
        f"Document:             "
        f"{result['filename']}"
    )

    print(
        f"Expected transactions: "
        f"{result['expected_transaction_count']}"
    )

    print(
        f"Predicted transactions:"
        f" {result['predicted_transaction_count']}"
    )

    print(
        f"Matched transactions: "
        f"{result['matched_transaction_count']}"
    )

    print("-" * 60)

    print(
        f"Precision:            "
        f"{result['transaction_precision']:.2f}%"
    )

    print(
        f"Recall:               "
        f"{result['transaction_recall']:.2f}%"
    )

    print(
        f"Transaction F1:       "
        f"{result['transaction_f1']:.2f}%"
    )

    print(
        f"Overall field accuracy:"
        f" {result['overall_field_accuracy']:.2f}%"
    )

    print("-" * 60)

    for (
        field_name,
        accuracy,
    ) in result["field_accuracy"].items():
        print(
            f"{field_name:22}"
            f"{accuracy:>8.2f}%"
        )

    print("-" * 60)

    print(
        f"Description similarity:"
        f" {result['average_description_similarity']:.2f}%"
    )

    print(
        f"False positives:       "
        f"{result['false_positives']}"
    )

    print(
        f"False negatives:       "
        f"{result['false_negatives']}"
    )

    print(
        f"Report:                "
        f"{output_path}"
    )

    print("=" * 60)


if __name__ == "__main__":
    main()