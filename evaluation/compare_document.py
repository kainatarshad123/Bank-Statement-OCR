from __future__ import annotations

import argparse
import json
import re
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


# ============================================================
# Normalization helpers
# ============================================================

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


def normalize_currency(value: Any) -> str | None:
    if value is None:
        return None

    text = str(value).strip().upper()

    return text or None


def normalize_account_identifier(
    value: Any,
) -> str | None:
    """
    Normalize an account identifier for evaluation only.

    Production remains responsible for masking sensitive account
    identifiers before returning them.
    """

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    # Preserve masking characters in predicted production values.
    if "*" in text:
        compact = re.sub(
            r"[^A-Za-z0-9*]",
            "",
            text,
        ).upper()

        return compact or None

    compact = re.sub(
        r"[^A-Za-z0-9]",
        "",
        text,
    ).upper()

    return compact or None


def mask_expected_account_identifier(
    value: Any,
) -> str | None:
    """
    Convert a verified ground-truth account identifier into the same
    privacy-preserving representation used by Recon.

    Example:

        DE89 3704 0044 0532 0130 00
        ->
        ******************3000
    """

    normalized = normalize_account_identifier(value)

    if normalized is None:
        return None

    if "*" in normalized:
        return normalized

    if len(normalized) < 4:
        return None

    visible = normalized[-4:]
    hidden_count = max(
        4,
        len(normalized) - 4,
    )

    return ("*" * hidden_count) + visible


def account_identifier_equal(
    expected: Any,
    predicted: Any,
) -> bool:
    """
    Compare a verified ground-truth identifier with Recon's masked
    production output.

    A raw unmasked prediction is intentionally not accepted here.
    This ensures evaluation does not reward a privacy regression.
    """

    if expected is None and predicted is None:
        return True

    if expected is None or predicted is None:
        return False

    expected_masked = mask_expected_account_identifier(
        expected
    )

    predicted_normalized = normalize_account_identifier(
        predicted
    )

    if (
        expected_masked is None
        or predicted_normalized is None
    ):
        return False

    # Production should expose a masked identifier, not the raw value.
    if "*" not in predicted_normalized:
        return False

    return predicted_normalized == expected_masked


def normalize_decimal(value: Any) -> Decimal | None:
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


def decimal_equal(
    expected: Any,
    predicted: Any,
) -> bool:
    return (
        normalize_decimal(expected)
        == normalize_decimal(predicted)
    )


def predicted_metadata_value(
    metadata: dict[str, Any],
    field_name: str,
) -> Any:
    """
    Return Recon's canonical predicted metadata value.

    Evaluation ground truth uses the logical field name
    ``account_number`` while production intentionally exposes only
    ``masked_account_number``. The alias is handled here without
    weakening the production privacy contract.
    """

    if field_name == "account_holder":
        field = metadata.get("account_holder")

        holder_value_missing = (
            field is None
            or (
                isinstance(field, dict)
                and field.get("value") is None
            )
        )

        if holder_value_missing:
            field = metadata.get(
                "account_holder_name"
            )

    elif field_name == "account_number":
        field = metadata.get("account_number")

        account_value_missing = (
            field is None
            or (
                isinstance(field, dict)
                and field.get("value") is None
            )
        )

        if account_value_missing:
            field = metadata.get(
                "masked_account_number"
            )
    else:
        field = metadata.get(field_name)

    if isinstance(field, dict):
        if "value" in field:
            return field.get("value")

        return field.get("raw_value")

    return field



# ============================================================
# Date normalization
# ============================================================

def normalize_date(
    value: Any,
    *,
    date_order: str | None = None,
) -> str | None:
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    # Already canonical.
    try:
        parsed = datetime.strptime(
            text,
            "%Y-%m-%d",
        )

        return parsed.date().isoformat()
    except ValueError:
        pass

    normalized_order = (
        str(date_order).upper()
        if date_order
        else None
    )

    if normalized_order == "DMY":
        formats = (
            "%d/%m/%Y",
            "%d-%m-%Y",
            "%d.%m.%Y",
        )

    elif normalized_order == "MDY":
        formats = (
            "%m/%d/%Y",
            "%m-%d-%Y",
            "%m.%d.%Y",
        )

    else:
        # Used only when Recon did not expose a date-order
        # decision. Try common representations conservatively.
        formats = (
            "%d/%m/%Y",
            "%m/%d/%Y",
            "%d-%m-%Y",
            "%m-%d-%Y",
            "%d.%m.%Y",
            "%m.%d.%Y",
        )

    for date_format in formats:
        try:
            parsed = datetime.strptime(
                text,
                date_format,
            )

            return parsed.date().isoformat()

        except ValueError:
            continue

    return None


# ============================================================
# Metadata comparison
# ============================================================

def compare_metadata(
    ground_truth: dict[str, Any],
    prediction_result: dict[str, Any],
) -> dict[str, Any]:
    nested_metadata = ground_truth.get("metadata")

    expected_metadata = (
        nested_metadata
        if isinstance(nested_metadata, dict) and nested_metadata
        else ground_truth
    )

    predicted_metadata = (
        prediction_result.get("metadata")
        or {}
    )

    date_order = predicted_metadata.get(
        "fallback_date_order"
    )

    fields = (
        "bank_name",
        "account_holder",
        "account_number",
        "currency",
        "statement_start_date",
        "statement_end_date",
        "opening_balance",
        "closing_balance",
    )

    field_results: dict[str, bool] = {}
    details: dict[str, Any] = {}

    for field_name in fields:
        expected = expected_metadata.get(
            field_name
        )

        predicted = predicted_metadata_value(
            predicted_metadata,
            field_name,
        )

        if field_name in {
            "opening_balance",
            "closing_balance",
        }:
            correct = decimal_equal(
                expected,
                predicted,
            )

        elif field_name == "account_number":
            correct = account_identifier_equal(
                expected,
                predicted,
            )

        elif field_name == "currency":
            correct = (
                normalize_currency(expected)
                == normalize_currency(predicted)
            )

        elif field_name in {
            "statement_start_date",
            "statement_end_date",
        }:
            expected_normalized = normalize_date(
                expected
            )

            predicted_normalized = normalize_date(
                predicted,
                date_order=date_order,
            )

            correct = (
                expected_normalized
                == predicted_normalized
            )

        else:
            correct = (
                normalize_text(expected)
                == normalize_text(predicted)
            )

        field_results[field_name] = correct

        details[field_name] = {
            "expected": expected,
            "predicted": predicted,
            "correct": correct,
        }

    correct_count = sum(
        1
        for correct in field_results.values()
        if correct
    )

    total_count = len(fields)

    accuracy = (
        correct_count
        / total_count
        * 100.0
        if total_count
        else 0.0
    )

    return {
        "correct_fields": correct_count,
        "total_fields": total_count,
        "accuracy": round(
            accuracy,
            2,
        ),
        "field_results": field_results,
        "details": details,
    }


# ============================================================
# Routing comparison
# ============================================================

def normalize_route_name(
    value: Any,
) -> str:
    """
    Normalize evaluator route labels.

    The evaluation ground truth describes the document/source route,
    while production may expose slightly different route spellings.
    """

    if value is None:
        return ""

    text = str(value).strip().casefold()

    text = re.sub(
        r"[\\s-]+",
        "_",
        text,
    )

    aliases = {
        "native": "native_text",
        "native_pdf": "native_text",
        "native_text": "native_text",
        "ocr": "ocr",
        "image": "ocr",
        "image_only": "ocr",
        "mixed": "mixed",
        "hybrid": "mixed",
    }

    return aliases.get(
        text,
        text,
    )


def _routing_int(
    value: Any,
) -> int:
    try:
        return max(
            0,
            int(value or 0),
        )
    except (TypeError, ValueError):
        return 0


def infer_initial_source_route(
    routing: dict[str, Any],
) -> tuple[str, str]:
    """
    Infer the initial/source routing decision separately from the final
    extraction route.

    Production may begin with native-text extraction and later finish on
    OCR/fallback. That transition must not be scored as a source-routing
    classification error.
    """

    for field_name in (
        "initial_route",
        "source_route",
        "classified_route",
        "detected_route",
    ):
        explicit_route = normalize_route_name(
            routing.get(field_name)
        )

        if explicit_route:
            return (
                explicit_route,
                f"explicit:{field_name}",
            )

    final_route = normalize_route_name(
        routing.get("route")
        or routing.get("selected_route")
    )

    reason = str(
        routing.get("reason")
        or ""
    ).strip().casefold()

    native_text_pages = _routing_int(
        routing.get("native_text_pages")
    )

    ocr_candidate_pages = _routing_int(
        routing.get("ocr_candidate_pages")
    )

    # Native text was detected and attempted first, but extraction later
    # transitioned to OCR/fallback.
    if reason.startswith(
        "native_text_extraction_failed"
    ):
        return (
            "native_text",
            "routing_reason:native_text_extraction_failed",
        )

    if reason == "sufficient_embedded_text_available":
        return (
            "native_text",
            "routing_reason:sufficient_embedded_text_available",
        )

    # No usable native text means OCR is the source route.
    if reason == "insufficient_native_text":
        if native_text_pages <= 0:
            return (
                "ocr",
                "routing_reason:insufficient_native_text",
            )

        if ocr_candidate_pages > 0:
            return (
                "mixed",
                "routing_evidence:mixed_native_and_ocr_pages",
            )

        return (
            "native_text",
            "routing_evidence:native_text_present",
        )

    # Generic evidence fallback for routing payloads that do not expose
    # one of the known transition reasons.
    if final_route == "native_text":
        return (
            "native_text",
            "final_route:native_text",
        )

    if final_route == "mixed":
        return (
            "mixed",
            "final_route:mixed",
        )

    if final_route == "ocr":
        if native_text_pages <= 0:
            return (
                "ocr",
                "routing_evidence:no_native_text",
            )

        if (
            native_text_pages > 0
            and ocr_candidate_pages > 0
        ):
            return (
                "mixed",
                "routing_evidence:mixed_native_and_ocr_pages",
            )

    return (
        final_route,
        "final_route_fallback",
    )


def compare_routing(
    ground_truth: dict[str, Any],
    prediction: dict[str, Any],
) -> dict[str, Any]:
    """
    Compare the expected source route with Recon's initial/source route.

    Final extraction route is reported separately because a correctly
    classified native statement may legitimately finish on OCR after
    deterministic extraction failure.
    """

    expected_route = normalize_route_name(
        ground_truth.get(
            "expected_route"
        )
    )

    routing = (
        prediction.get("extraction_routing")
        or {}
    )

    final_route = normalize_route_name(
        routing.get("route")
        or routing.get("selected_route")
    )

    (
        initial_source_route,
        inference_method,
    ) = infer_initial_source_route(
        routing
    )

    source_correct = (
        expected_route
        == initial_source_route
    )

    final_route_correct = (
        expected_route
        == final_route
    )

    fallback = routing.get(
        "fallback"
    )

    if not isinstance(fallback, dict):
        fallback = {}

    fallback_decision = fallback.get(
        "decision"
    )

    if not isinstance(
        fallback_decision,
        dict,
    ):
        fallback_decision = {}

    return {
        # Backward-compatible evaluator fields.
        # run_benchmark.py can continue aggregating routing["accuracy"].
        "expected": expected_route,
        "predicted": initial_source_route,
        "correct": source_correct,
        "accuracy": (
            100.0
            if source_correct
            else 0.0
        ),

        # Explicit semantics.
        "metric": "initial_source_route",
        "initial_source_route": initial_source_route,
        "initial_source_route_inference": inference_method,

        # Final route remains visible rather than being discarded.
        "final_route": final_route,
        "final_route_matches_expected": final_route_correct,
        "final_route_accuracy": (
            100.0
            if final_route_correct
            else 0.0
        ),

        # Fallback behavior is a separate operational dimension.
        "fallback_used": bool(
            fallback.get("used")
        ),
        "fallback_reason": fallback_decision.get(
            "reason"
        ),
        "routing_transition_reason": routing.get(
            "reason"
        ),
    }


# ============================================================
# Reconciliation comparison
# ============================================================

def compare_reconciliation(
    ground_truth: dict[str, Any],
    prediction_result: dict[str, Any],
) -> dict[str, Any]:
    nested_expected = ground_truth.get(
        "expected_reconciliation"
    )

    expected = (
        nested_expected
        if isinstance(nested_expected, dict)
        and nested_expected
        else {
            "is_reconciled": ground_truth.get(
                "expected_reconciled"
            ),
            "opening_balance": ground_truth.get(
                "opening_balance"
            ),
            "closing_balance": ground_truth.get(
                "closing_balance"
            ),
        }
    )

    predicted = (
        prediction_result.get(
            "reconciliation"
        )
        or {}
    )

    candidate_fields = (
        "is_reconciled",
        "opening_balance",
        "closing_balance",
        "total_debits",
        "total_credits",
        "balance_difference",
    )

    fields = tuple(
        field_name
        for field_name in candidate_fields
        if field_name in expected
    )

    field_results: dict[str, bool] = {}
    details: dict[str, Any] = {}

    for field_name in fields:
        expected_value = expected.get(
            field_name
        )

        predicted_value = predicted.get(
            field_name
        )

        if field_name == "is_reconciled":
            correct = (
                bool(expected_value)
                == bool(predicted_value)
            )

        else:
            correct = decimal_equal(
                expected_value,
                predicted_value,
            )

        field_results[field_name] = correct

        details[field_name] = {
            "expected": expected_value,
            "predicted": predicted_value,
            "correct": correct,
        }

    correct_count = sum(
        1
        for correct in field_results.values()
        if correct
    )

    total_count = len(fields)

    accuracy = (
        correct_count
        / total_count
        * 100.0
        if total_count
        else 0.0
    )

    return {
        "correct_fields": correct_count,
        "total_fields": total_count,
        "accuracy": round(
            accuracy,
            2,
        ),
        "field_results": field_results,
        "details": details,
    }


# ============================================================
# Complete document comparison
# ============================================================

def compare_document(
    ground_truth: dict[str, Any],
    prediction: dict[str, Any],
) -> dict[str, Any]:
    prediction_result = (
        prediction.get("result")
        or {}
    )

    metadata = compare_metadata(
        ground_truth,
        prediction_result,
    )

    routing = compare_routing(
        ground_truth,
        prediction,
    )

    reconciliation = (
        compare_reconciliation(
            ground_truth,
            prediction_result,
        )
    )

    return {
        "document_id": ground_truth.get(
            "document_id"
        ),
        "filename": ground_truth.get(
            "filename"
        ),
        "dataset_split": ground_truth.get(
            "dataset_split"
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
        "processing_status": (
            prediction_result.get(
                "processing_status"
            )
        ),
        "requires_review": (
            prediction_result.get(
                "requires_review"
            )
        ),
        "metadata": metadata,
        "routing": routing,
        "reconciliation": reconciliation,
    }


# ============================================================
# CLI
# ============================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare Recon metadata, routing, and "
            "reconciliation against manually verified "
            "ground truth."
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

    result = compare_document(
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
        / f"{document_id}_document_metrics.json"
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
    print("RECON — DOCUMENT EVALUATION")
    print("=" * 60)

    print(
        f"Document:               "
        f"{result['filename']}"
    )

    print(
        f"Country:                "
        f"{result['country']}"
    )

    print(
        f"Language:               "
        f"{result['language']}"
    )

    print(
        f"Document type:          "
        f"{result['document_type']}"
    )

    print("-" * 60)

    print(
        f"Metadata accuracy:      "
        f"{result['metadata']['accuracy']:.2f}%"
    )

    print(
        f"Routing accuracy:       "
        f"{result['routing']['accuracy']:.2f}%"
    )

    print(
        f"Reconciliation accuracy:"
        f" {result['reconciliation']['accuracy']:.2f}%"
    )

    print("-" * 60)

    print(
        f"Expected route:         "
        f"{result['routing']['expected']}"
    )

    print(
        f"Predicted route:        "
        f"{result['routing']['predicted']}"
    )

    print(
        f"Processing status:      "
        f"{result['processing_status']}"
    )

    print(
        f"Requires review:        "
        f"{result['requires_review']}"
    )

    print("-" * 60)

    print("Metadata fields:")

    for (
        field_name,
        correct,
    ) in result[
        "metadata"
    ][
        "field_results"
    ].items():
        status = (
            "PASS"
            if correct
            else "FAIL"
        )

        print(
            f"  {field_name:24}"
            f"{status}"
        )

    print("-" * 60)

    print("Reconciliation fields:")

    for (
        field_name,
        correct,
    ) in result[
        "reconciliation"
    ][
        "field_results"
    ].items():
        status = (
            "PASS"
            if correct
            else "FAIL"
        )

        print(
            f"  {field_name:24}"
            f"{status}"
        )

    print("-" * 60)

    print(
        f"Report:                 "
        f"{output_path}"
    )

    print("=" * 60)


if __name__ == "__main__":
    main()
