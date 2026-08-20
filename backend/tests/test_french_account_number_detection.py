from experiments.metadata.extract_statement_metadata import (
    _extract_account_number,
)


RAW_ACCOUNT = "1234567890"
MASKED_ACCOUNT = "******7890"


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
            "x1": 300.0,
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


def assert_private_account_result(
    result,
) -> None:
    payload = result.as_dict()

    assert result.value == MASKED_ACCOUNT
    assert (
        result.raw_value
        == "[REDACTED_ACCOUNT_NUMBER]"
    )
    assert result.needs_review is False

    # The protected raw identifier must not survive
    # anywhere in production metadata/provenance.
    assert RAW_ACCOUNT not in str(payload)


def test_french_compte_degree_symbol() -> None:
    result = _extract_account_number(
        [
            build_line(
                "Votre compte n° 1234567890"
            ),
        ]
    )

    assert_private_account_result(result)


def test_french_compte_no_form() -> None:
    result = _extract_account_number(
        [
            build_line(
                "Compte no 1234567890"
            ),
        ]
    )

    assert_private_account_result(result)


def test_french_numero_de_compte_form() -> None:
    result = _extract_account_number(
        [
            build_line(
                "Numéro de compte 1234567890"
            ),
        ]
    )

    assert_private_account_result(result)


def test_prefixed_account_reference_line() -> None:
    result = _extract_account_number(
        [
            build_line(
                "Référence du compte "
                "Votre compte n° 1234567890"
            ),
        ]
    )

    assert_private_account_result(result)


def test_narrative_compte_does_not_match() -> None:
    result = _extract_account_number(
        [
            build_line(
                "Le relevé de compte représente "
                "toutes les opérations."
            ),
        ]
    )

    assert result.value is None