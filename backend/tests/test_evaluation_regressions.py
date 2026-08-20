"""Regression tests discovered during Recon benchmark evaluation."""

from experiments.pipeline.process_statement import (
    determine_processing_status,
)

from experiments.pipeline.process_statement_with_fallback import (
    _infer_numeric_date_order,
)


def test_infers_dmy_from_unambiguous_statement_end_date() -> None:
    metadata = {
        "statement_start_date": {
            "value": "01/08/2026",
        },
        "statement_end_date": {
            "value": "31/08/2026",
        },
    }

    result = _infer_numeric_date_order(
        metadata,
        default="MDY",
    )

    assert result == "DMY"


def test_infers_mdy_from_unambiguous_statement_end_date() -> None:
    metadata = {
        "statement_start_date": {
            "value": "08/01/2026",
        },
        "statement_end_date": {
            "value": "08/31/2026",
        },
    }

    result = _infer_numeric_date_order(
        metadata,
        default="DMY",
    )

    assert result == "MDY"


def test_ambiguous_dates_preserve_default_order() -> None:
    metadata = {
        "statement_start_date": {
            "value": "01/08/2026",
        },
        "statement_end_date": {
            "value": "08/09/2026",
        },
    }

    result = _infer_numeric_date_order(
        metadata,
        default="MDY",
    )

    assert result == "MDY"


def test_review_required_transaction_propagates_to_statement() -> None:
    metadata = {
        "review_status": "passed",
    }

    reconciliation_result = {
        "reconciliation": {
            "status": "reconciled",
        },
        "transactions": [
            {
                "status": "valid",
            },
            {
                "status": "review_required",
            },
        ],
    }

    result = determine_processing_status(
        metadata,
        reconciliation_result,
        [],
    )

    assert result == "review_required"


def test_invalid_transaction_propagates_to_statement() -> None:
    metadata = {
        "review_status": "passed",
    }

    reconciliation_result = {
        "reconciliation": {
            "status": "reconciled",
        },
        "transactions": [
            {
                "status": "invalid",
            },
        ],
    }

    result = determine_processing_status(
        metadata,
        reconciliation_result,
        [],
    )

    assert result == "review_required"


def test_valid_reconciled_statement_can_complete() -> None:
    metadata = {
        "review_status": "passed",
    }

    reconciliation_result = {
        "reconciliation": {
            "status": "reconciled",
        },
        "transactions": [
            {
                "status": "valid",
            },
            {
                "status": "valid",
            },
        ],
    }

    result = determine_processing_status(
        metadata,
        reconciliation_result,
        [],
    )

    assert result == "completed"