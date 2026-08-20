from experiments.metadata.extract_statement_metadata import (
    _extract_account_number,
)


GERMAN_IBAN = "DE89 3704 0044 0532 0130 00"


def _line(text: str) -> dict:
    return {
        "page_number": 1,
        "text": text,
        "bounding_box": {
            "x0": 40.0,
            "y0": 100.0,
            "x1": 300.0,
            "y1": 115.0,
            "page_width": 595.0,
            "page_height": 842.0,
            "coordinate_origin": "top_left",
        },
        "ocr_confidence": 0.95,
        "words": [],
        "extraction_method": "native_text",
    }


def test_standalone_iban_is_detected_and_masked() -> None:
    result = _extract_account_number(
        [
            _line("KONTOAUSZUG"),
            _line(GERMAN_IBAN),
            _line("Datum Buchungstext Soll Haben Saldo"),
        ]
    )

    assert result.value is not None

    # Recon must never expose the complete account identifier.
    assert GERMAN_IBAN not in str(result.value)
    assert "DE89370400440532013000" not in str(
        result.value
    )

    # Only the final four account characters remain visible.
    assert str(result.value).endswith("3000")
    assert "*" in str(result.value)

    assert (
        result.raw_value
        == "[REDACTED_ACCOUNT_NUMBER]"
    )

    assert result.needs_review is False


def test_unrelated_standalone_text_is_not_an_iban() -> None:
    result = _extract_account_number(
        [
            _line("KONTOAUSZUG"),
            _line("Musterbank Deutschland"),
            _line("Datum Buchungstext Soll Haben Saldo"),
        ]
    )

    assert result.value is None