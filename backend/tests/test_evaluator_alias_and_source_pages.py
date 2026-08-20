from evaluation.compare_document import (
    predicted_metadata_value,
)
from evaluation.compare_transactions import (
    page_number_matches,
)


def test_account_holder_uses_production_alias() -> None:
    metadata = {
        "account_holder_name": {
            "value": "M Vincent Time",
            "confidence": 0.50,
        }
    }

    assert (
        predicted_metadata_value(
            metadata,
            "account_holder",
        )
        == "M Vincent Time"
    )


def test_legacy_account_holder_still_supported() -> None:
    metadata = {
        "account_holder": {
            "value": "Test Customer",
        }
    }

    assert (
        predicted_metadata_value(
            metadata,
            "account_holder",
        )
        == "Test Customer"
    )


def test_canonical_source_page_matches() -> None:
    expected = {
        "page_number": 1,
    }

    predicted = {
        "source": {
            "page_number": 1,
        }
    }

    assert page_number_matches(
        expected,
        predicted,
    )


def test_verified_duplicate_source_page_matches() -> None:
    expected = {
        "page_number": 1,
        "acceptable_page_numbers": [1, 2],
    }

    predicted = {
        "source": {
            "page_number": 2,
        }
    }

    assert page_number_matches(
        expected,
        predicted,
    )


def test_unverified_source_page_does_not_match() -> None:
    expected = {
        "page_number": 1,
        "acceptable_page_numbers": [1, 2],
    }

    predicted = {
        "source": {
            "page_number": 3,
        }
    }

    assert not page_number_matches(
        expected,
        predicted,
    )