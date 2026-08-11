from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from experiments.metadata.extract_statement_metadata import (
    extract_metadata_from_json,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OCR_RESULT_PATH = (
    PROJECT_ROOT
    / "development_artifacts"
    / "generated_results"
    / "ocr_pipeline_result.json"
)


@pytest.fixture(scope="module")
def metadata_result() -> dict[str, Any]:
    if not OCR_RESULT_PATH.exists():
        pytest.skip(
            f"Regression fixture not found: {OCR_RESULT_PATH}"
        )

    metadata = extract_metadata_from_json(OCR_RESULT_PATH)
    return metadata.as_dict()


def test_real_ocr_metadata_values_are_extracted(
    metadata_result: dict[str, Any],
) -> None:
    assert metadata_result["country_code"]["value"] == "US"
    assert metadata_result["currency"]["value"] == "USD"

    assert (
        metadata_result["account_type"]["value"]
        == "Relationship Checking"
    )

    assert (
        metadata_result["masked_account_number"]["value"]
        == "****5678"
    )

    assert (
        metadata_result["statement_start_date"]["value"]
        == "October 10"
    )

    assert (
        metadata_result["statement_end_date"]["value"]
        == "November 9"
    )

    assert metadata_result["opening_balance"]["value"] == "69.96"
    assert metadata_result["closing_balance"]["value"] == "586.71"


def test_real_balance_validation_passes(
    metadata_result: dict[str, Any],
) -> None:
    assert metadata_result["balance_change"] == "516.75"

    assert (
        metadata_result["balance_validation_status"]
        == "passed"
    )

    assert metadata_result["balance_warnings"] == []


def test_real_warning_output_is_canonical(
    metadata_result: dict[str, Any],
) -> None:
    warnings = metadata_result["metadata_warnings"]

    assert warnings == [
        "statement_period_year_missing",
        "bank_name_missing",
    ]

    assert "statement_date_year_missing" not in warnings
    assert "statement_start_date_needs_review" not in warnings
    assert "statement_end_date_needs_review" not in warnings

    assert metadata_result["review_status"] == "review_required"


def test_real_metadata_preserves_source_coordinates(
    metadata_result: dict[str, Any],
) -> None:
    source = metadata_result["opening_balance"]["source"]

    assert source is not None
    assert source["page_number"] == 1

    bounding_box = source["bounding_box"]

    assert bounding_box["coordinate_origin"] == "top_left"
    assert bounding_box["page_width"] == pytest.approx(612.0)
    assert bounding_box["page_height"] == pytest.approx(792.0)

    assert bounding_box["x1"] > bounding_box["x0"]
    assert bounding_box["y1"] > bounding_box["y0"]


def test_full_account_number_never_leaks(
    metadata_result: dict[str, Any],
) -> None:
    serialized_result = str(metadata_result)

    assert "12345678" not in serialized_result

    assert (
        metadata_result["masked_account_number"]["raw_value"]
        == "[REDACTED_ACCOUNT_NUMBER]"
    )

    assert (
        "****5678"
        in metadata_result["masked_account_number"]["source"][
            "line_text"
        ]
    )

    assert (
        "****5678"
        in metadata_result["account_type"]["source"]["line_text"]
    )


def test_private_address_is_not_exposed_by_country_source(
    metadata_result: dict[str, Any],
) -> None:
    country_source = metadata_result["country_code"]["source"]

    assert country_source is not None
    assert country_source["line_text"] == "USA"

    serialized_country = str(
        metadata_result["country_code"]
    ).upper()

    assert "SHERIDAN" not in serialized_country
    assert "DRIVE" not in serialized_country
    assert "03087" not in serialized_country
