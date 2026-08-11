from __future__ import annotations

from experiments.metadata.extract_statement_metadata import (
    determine_metadata_review_status,
    normalize_metadata_warnings,
)


def test_duplicate_year_warnings_are_canonicalized() -> None:
    result = normalize_metadata_warnings(
        [
            "statement_period_year_missing",
            "statement_date_year_missing",
        ]
    )

    assert result == ["statement_period_year_missing"]


def test_date_review_warnings_are_removed_when_year_is_missing() -> None:
    result = normalize_metadata_warnings(
        [
            "statement_period_year_missing",
            "statement_start_date_needs_review",
            "statement_end_date_needs_review",
        ]
    )

    assert result == ["statement_period_year_missing"]


def test_warning_order_is_preserved_while_deduplicating() -> None:
    result = normalize_metadata_warnings(
        [
            "bank_name_missing",
            "currency_missing",
            "bank_name_missing",
        ]
    )

    assert result == [
        "bank_name_missing",
        "currency_missing",
    ]


def test_no_warnings_are_approved() -> None:
    assert determine_metadata_review_status([]) == "approved"


def test_informational_warning_does_not_force_review() -> None:
    assert (
        determine_metadata_review_status(["bank_name_missing"])
        == "approved"
    )


def test_missing_statement_year_requires_review() -> None:
    assert (
        determine_metadata_review_status(
            ["statement_period_year_missing"]
        )
        == "review_required"
    )


def test_balance_warning_requires_review() -> None:
    assert (
        determine_metadata_review_status(
            ["opening_balance_unrecognized"]
        )
        == "review_required"
    )


def test_unknown_warning_is_handled_conservatively() -> None:
    assert (
        determine_metadata_review_status(
            ["unrecognized_metadata_condition"]
        )
        == "review_required"
    )
