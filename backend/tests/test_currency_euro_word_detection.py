from experiments.metadata.extract_statement_metadata import (
    _extract_currency,
)


def build_line(
    text: str,
    *,
    page_number: int = 1,
) -> dict:
    return {
        "text": text,
        "page_number": page_number,
        "bounding_box": {
            "x0": 10.0,
            "y0": 20.0,
            "x1": 200.0,
            "y1": 40.0,
            "page_width": 595.0,
            "page_height": 842.0,
            "coordinate_origin": "top_left",
        },
        "words": [
            {
                "text": text,
                "ocr_confidence": 0.90,
            }
        ],
        "ocr_confidence": 0.90,
        "extraction_method": "native_text",
    }


def test_standalone_euros_detects_eur() -> None:
    result = _extract_currency(
        [
            build_line("EUROS"),
        ]
    )

    assert result.value == "EUR"
    assert result.raw_value == "EUROS"
    assert result.needs_review is False


def test_standalone_euro_detects_eur() -> None:
    result = _extract_currency(
        [
            build_line("EURO"),
        ]
    )

    assert result.value == "EUR"
    assert result.raw_value == "EURO"
    assert result.needs_review is False


def test_reconstructed_repeated_euros_detects_eur() -> None:
    result = _extract_currency(
        [
            build_line("DÉBIT CRÉDIT"),
            build_line("EUROS EUROS"),
        ]
    )

    assert result.value == "EUR"
    assert result.raw_value == "EUROS EUROS"
    assert result.needs_review is False


def test_multiple_repeated_labels_are_supported() -> None:
    result = _extract_currency(
        [
            build_line("EURO EURO EURO"),
        ]
    )

    assert result.value == "EUR"


def test_narrative_euros_does_not_force_eur() -> None:
    result = _extract_currency(
        [
            build_line(
                "The customer paid several amounts in euros."
            ),
        ]
    )

    assert result.value is None


def test_narrative_euro_symbol_still_uses_symbol_rule() -> None:
    result = _extract_currency(
        [
            build_line(
                "Transaction amount 25 \u20ac"
            ),
        ]
    )

    assert result.value == "EUR"