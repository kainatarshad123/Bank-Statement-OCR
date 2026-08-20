from experiments.metadata.extract_statement_metadata import (
    _extract_currency,
)


def _line(
    text: str,
    *,
    page_number: int = 1,
) -> dict:
    return {
        "page_number": page_number,
        "text": text,
        "bounding_box": {
            "x0": 10.0,
            "y0": 10.0,
            "x1": 500.0,
            "y1": 30.0,
            "page_width": 595.0,
            "page_height": 842.0,
            "coordinate_origin": "top_left",
        },
        "ocr_confidence": 0.95,
        "words": [],
        "extraction_method": "native_text",
    }


def test_explicit_eur_code_is_detected() -> None:
    result = _extract_currency(
        [
            _line(
                "Currency EUR"
            )
        ]
    )

    assert result.value == "EUR"
    assert result.needs_review is False


def test_euro_symbol_in_table_header_is_detected() -> None:
    result = _extract_currency(
        [
            _line(
                "Datum Buchungstext Soll (€) Haben (€) Saldo (€)"
            )
        ]
    )

    assert result.value == "EUR"
    assert result.raw_value == "€"
    assert result.needs_review is False


def test_multiple_euro_symbol_headers_are_detected() -> None:
    result = _extract_currency(
        [
            _line("Soll (€)"),
            _line("Haben (€)"),
            _line("Saldo (€)"),
        ]
    )

    assert result.value == "EUR"
    assert result.needs_review is False


def test_no_currency_evidence_returns_empty_field() -> None:
    result = _extract_currency(
        [
            _line(
                "Date Description Debit Credit Balance"
            )
        ]
    )

    assert result.value is None