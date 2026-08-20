import json

from experiments.pipeline.process_statement_with_fallback import (
    _fallback_metadata,
)


RAW_ACCOUNT = "TEST-ACC-HI-2026"


class FakeProvider:
    provider_name = "test_provider"
    model_name = "test_model"


def test_fallback_account_number_is_masked() -> None:
    metadata = {
        "account_number": {
            "value": RAW_ACCOUNT,
            "confidence": 0.95,
            "source": "multilingual_api_fallback",
            "raw_value": RAW_ACCOUNT,
            "needs_review": True,
        }
    }

    result = _fallback_metadata(
        metadata=metadata,
        provider=FakeProvider(),
        detected_language="hi",
        detected_language_confidence=0.95,
        provider_confidence=0.95,
        provider_warnings=[],
    )

    assert "account_number" not in result

    masked = result["masked_account_number"]

    assert masked["value"] is not None
    assert masked["value"].endswith("2026")
    assert "*" in masked["value"]

    assert (
        masked["raw_value"]
        == "[REDACTED_ACCOUNT_NUMBER]"
    )


def test_raw_account_is_not_present_anywhere_in_public_metadata() -> None:
    metadata = {
        "account_number": {
            "value": RAW_ACCOUNT,
            "confidence": 0.95,
            "source": "multilingual_api_fallback",
            "raw_value": RAW_ACCOUNT,
            "needs_review": True,
        },
        "currency": {
            "value": "INR",
        },
    }

    result = _fallback_metadata(
        metadata=metadata,
        provider=FakeProvider(),
        detected_language="hi",
        detected_language_confidence=0.95,
        provider_confidence=0.95,
        provider_warnings=[],
    )

    serialized = json.dumps(
        result,
        ensure_ascii=False,
    )

    assert RAW_ACCOUNT not in serialized


def test_invalid_provider_account_is_not_exposed_raw() -> None:
    metadata = {
        "account_number": {
            "value": "12",
            "confidence": 0.50,
            "source": "multilingual_api_fallback",
            "raw_value": "12",
            "needs_review": True,
        }
    }

    result = _fallback_metadata(
        metadata=metadata,
        provider=FakeProvider(),
        detected_language=None,
        detected_language_confidence=None,
        provider_confidence=0.50,
        provider_warnings=[],
    )

    assert "account_number" not in result

    masked = result[
        "masked_account_number"
    ]

    assert masked["value"] is None
    assert masked["needs_review"] is True