from __future__ import annotations

from typing import Any

from experiments.metadata.extract_statement_metadata import (
    extract_statement_metadata,
    mask_account_number,
)


def make_line(
    text: str,
    *,
    page_number: int = 1,
    confidence: float = 0.96,
    y0: float = 10.0,
) -> dict[str, Any]:
    words = []

    for word in text.split():
        words.append(
            {
                "text": word,
                "ocr_confidence": confidence,
            }
        )

    return {
        "page_number": page_number,
        "text": text,
        "words": words,
        "bounding_box": {
            "x0": 10.0,
            "y0": y0,
            "x1": 500.0,
            "y1": y0 + 12.0,
            "page_width": 612.0,
            "page_height": 792.0,
            "coordinate_origin": "top_left",
        },
    }


def sample_statement_lines() -> list[dict[str, Any]]:
    return [
        make_line("SAMPLE", y0=10.0),
        make_line("Statement of Account", y0=25.0),
        make_line("12345678", y0=40.0),
        make_line("JAMES C. MORRISON", y0=100.0),
        make_line("1765 SHERIDAN DRIVE", y0=115.0),
        make_line("YOUR CITY, USA 03087", y0=130.0),
        make_line("Summary of Your Account", y0=200.0),
        make_line(
            "Beginning balance on October 10 $69.96 "
            "Avg Collected Balance $643.24",
            y0=215.0,
        ),
        make_line(
            "Ending balance on November 9 $586.71 "
            "Average Balance for APY $643.24",
            y0=230.0,
        ),
        make_line(
            "Activity for Relationship Checking Account #12345678",
            y0=245.0,
        ),
        make_line(
            "Account # 12345678",
            page_number=2,
            y0=20.0,
        ),
    ]


def test_account_number_is_masked() -> None:
    assert mask_account_number("12345678") == "****5678"


def test_full_account_number_is_not_returned() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())
    result = metadata.as_dict()

    assert result["masked_account_number"]["value"] == "****5678"
    assert (
        result["masked_account_number"]["raw_value"]
        == "[REDACTED_ACCOUNT_NUMBER]"
    )
    assert "12345678" not in str(result["masked_account_number"])


def test_extracts_account_holder_with_address_context() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert metadata.account_holder_name.value == "James C. Morrison"
    assert metadata.account_holder_name.needs_review is False


def test_extracts_account_type() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert metadata.account_type.value == "Relationship Checking"


def test_extracts_country_and_currency() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert metadata.country_code.value == "US"
    assert metadata.currency.value == "USD"


def test_extracts_opening_and_closing_balances() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert str(metadata.opening_balance.value) == "69.96"
    assert str(metadata.closing_balance.value) == "586.71"


def test_partial_statement_dates_require_review() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert metadata.statement_start_date.value == "October 10"
    assert metadata.statement_end_date.value == "November 9"
    assert metadata.statement_start_date.needs_review is True
    assert metadata.statement_end_date.needs_review is True
    assert (
        "statement_period_year_missing"
        in metadata.metadata_warnings
    )


def test_missing_bank_name_is_not_invented() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert metadata.bank_name.value is None
    assert "bank_name_missing" in metadata.metadata_warnings


def test_sources_preserve_page_and_bounding_box() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())
    source = metadata.opening_balance.source

    assert source is not None
    assert source.page_number == 1
    assert source.bounding_box["coordinate_origin"] == "top_left"


def test_result_requires_review_when_metadata_is_incomplete() -> None:
    metadata = extract_statement_metadata(sample_statement_lines())

    assert metadata.review_status == "review_required"
    assert 0.0 < metadata.metadata_confidence <= 1.0
