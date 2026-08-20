from evaluation.compare_document import (
    account_identifier_equal,
    mask_expected_account_identifier,
    predicted_metadata_value,
)


FULL_IBAN = "DE89 3704 0044 0532 0130 00"
MASKED_IBAN = "******************3000"


def test_expected_iban_is_masked_for_evaluation() -> None:
    assert (
        mask_expected_account_identifier(FULL_IBAN)
        == MASKED_IBAN
    )


def test_masked_prediction_matches_full_ground_truth() -> None:
    assert account_identifier_equal(
        FULL_IBAN,
        MASKED_IBAN,
    )


def test_wrong_masked_account_does_not_match() -> None:
    assert not account_identifier_equal(
        FULL_IBAN,
        "******************9999",
    )


def test_unmasked_prediction_is_not_accepted() -> None:
    assert not account_identifier_equal(
        FULL_IBAN,
        FULL_IBAN,
    )


def test_account_number_uses_masked_production_alias() -> None:
    metadata = {
        "masked_account_number": {
            "value": MASKED_IBAN,
            "confidence": 0.95,
        }
    }

    assert (
        predicted_metadata_value(
            metadata,
            "account_number",
        )
        == MASKED_IBAN
    )