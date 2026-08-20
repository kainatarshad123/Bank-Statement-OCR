from __future__ import annotations

from evaluation.compare_document import compare_routing


def test_native_source_route_is_not_penalized_for_ocr_fallback(
) -> None:
    result = compare_routing(
        {
            "expected_route": "native",
        },
        {
            "extraction_routing": {
                "route": "ocr",
                "reason": (
                    "native_text_extraction_failed_ocr_fallback"
                ),
                "native_text_pages": 1,
                "ocr_candidate_pages": 1,
                "fallback": {
                    "used": True,
                    "decision": {
                        "reason": (
                            "deterministic_extraction_"
                            "produced_no_transactions"
                        ),
                    },
                },
            },
        },
    )

    assert result["accuracy"] == 100.0
    assert result["predicted"] == "native_text"
    assert result["initial_source_route"] == "native_text"

    assert result["final_route"] == "ocr"
    assert result["final_route_accuracy"] == 0.0
    assert result["fallback_used"] is True


def test_image_only_statement_is_classified_as_ocr(
) -> None:
    result = compare_routing(
        {
            "expected_route": "ocr",
        },
        {
            "extraction_routing": {
                "route": "ocr",
                "reason": "insufficient_native_text",
                "native_text_pages": 0,
                "ocr_candidate_pages": 1,
            },
        },
    )

    assert result["accuracy"] == 100.0
    assert result["predicted"] == "ocr"
    assert result["final_route"] == "ocr"
    assert result["final_route_accuracy"] == 100.0


def test_partially_native_document_can_be_classified_as_mixed(
) -> None:
    result = compare_routing(
        {
            "expected_route": "mixed",
        },
        {
            "extraction_routing": {
                "route": "ocr",
                "reason": "insufficient_native_text",
                "native_text_pages": 1,
                "ocr_candidate_pages": 1,
            },
        },
    )

    assert result["accuracy"] == 100.0
    assert result["predicted"] == "mixed"
    assert result["final_route"] == "ocr"


def test_direct_native_route_remains_native(
) -> None:
    result = compare_routing(
        {
            "expected_route": "native_text",
        },
        {
            "extraction_routing": {
                "route": "native_text",
                "reason": "sufficient_embedded_text_available",
                "native_text_pages": 1,
                "ocr_candidate_pages": 0,
            },
        },
    )

    assert result["accuracy"] == 100.0
    assert result["predicted"] == "native_text"
    assert result["final_route"] == "native_text"
