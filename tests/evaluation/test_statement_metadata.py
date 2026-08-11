from __future__ import annotations

from decimal import Decimal

import pytest

from experiments.metadata.statement_metadata import (
    MetadataField,
    MetadataSource,
    StatementMetadata,
    build_empty_statement_metadata,
)


def sample_bounding_box() -> dict[str, float | str]:
    return {
        "x0": 90.0,
        "y0": 375.0,
        "x1": 310.0,
        "y1": 390.0,
        "page_width": 612.0,
        "page_height": 792.0,
        "coordinate_origin": "top_left",
    }


def sample_source(
    line_text: str = "Beginning balance on October 10 $69.96",
) -> MetadataSource:
    return MetadataSource(
        page_number=1,
        bounding_box=sample_bounding_box(),
        line_text=line_text,
        extraction_method="ocr",
        confidence=0.96,
    )


def missing_field() -> MetadataField:
    return MetadataField(
        value=None,
        confidence=0.0,
        source=None,
        needs_review=True,
    )


def test_metadata_source_preserves_pdf_coordinates() -> None:
    source = sample_source()
    result = source.as_dict()

    assert result["page_number"] == 1
    assert result["extraction_method"] == "ocr"
    assert result["confidence"] == pytest.approx(0.96)
    assert result["bounding_box"]["coordinate_origin"] == "top_left"


def test_decimal_metadata_value_is_json_compatible() -> None:
    field = MetadataField(
        value=Decimal("69.96"),
        raw_value="$69.96",
        confidence=0.96,
        source=sample_source(),
        needs_review=False,
    )

    result = field.as_dict()

    assert result["value"] == "69.96"
    assert result["raw_value"] == "$69.96"
    assert result["needs_review"] is False


def test_extracted_value_requires_source() -> None:
    with pytest.raises(
        ValueError,
        match="must have a source",
    ):
        MetadataField(
            value="USD",
            confidence=0.90,
            source=None,
        )


def test_metadata_confidence_must_be_valid() -> None:
    with pytest.raises(
        ValueError,
        match="between 0.0 and 1.0",
    ):
        MetadataField(
            value=None,
            confidence=1.5,
            source=None,
        )


def test_empty_statement_metadata_is_safe() -> None:
    metadata = build_empty_statement_metadata()
    result = metadata.as_dict()

    assert result["bank_name"]["value"] is None
    assert result["masked_account_number"]["value"] is None
    assert result["opening_balance"]["value"] is None
    assert result["metadata_confidence"] == 0.0
    assert "metadata_not_extracted" in result["metadata_warnings"]


def test_statement_date_order_is_validated() -> None:
    start_source = sample_source(
        "Statement period: 2026-11-09 to 2026-10-10"
    )
    end_source = sample_source(
        "Statement period: 2026-11-09 to 2026-10-10"
    )

    with pytest.raises(
        ValueError,
        match="start date cannot be later",
    ):
        StatementMetadata(
            bank_name=missing_field(),
            country_code=missing_field(),
            currency=missing_field(),
            account_holder_name=missing_field(),
            masked_account_number=missing_field(),
            account_type=missing_field(),
            statement_start_date=MetadataField(
                value="2026-11-09",
                confidence=0.90,
                source=start_source,
            ),
            statement_end_date=MetadataField(
                value="2026-10-10",
                confidence=0.90,
                source=end_source,
            ),
            opening_balance=missing_field(),
            closing_balance=missing_field(),
            metadata_confidence=0.50,
        )
