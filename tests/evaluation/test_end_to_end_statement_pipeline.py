from __future__ import annotations

from pathlib import Path

import pytest

from experiments.pipeline.process_statement_safely import (
    StatementProcessingOutcome,
    process_statement_safely,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

REAL_STATEMENT_PATH = (
    PROJECT_ROOT
    / "private_data"
    / "statements"
    / "test_statement.pdf"
)


@pytest.fixture(scope="module")
def real_outcome() -> StatementProcessingOutcome:
    return process_statement_safely(
        REAL_STATEMENT_PATH,
        currency="USD",
    )


def test_real_statement_processing_succeeds(
    real_outcome: StatementProcessingOutcome,
) -> None:
    assert real_outcome.succeeded is True
    assert real_outcome.error is None

    assert real_outcome.processing_status in {
        "completed",
        "review_required",
    }


def test_real_statement_is_routed_to_ocr(
    real_outcome: StatementProcessingOutcome,
) -> None:
    assert (
        real_outcome.extraction_routing
        is not None
    )

    assert real_outcome.extraction_routing[
        "route"
    ] == "ocr"


def test_real_statement_returns_21_transactions(
    real_outcome: StatementProcessingOutcome,
) -> None:
    assert real_outcome.result is not None

    assert real_outcome.result[
        "transaction_count"
    ] == 21


def test_real_statement_reconciles(
    real_outcome: StatementProcessingOutcome,
) -> None:
    assert real_outcome.result is not None

    assert real_outcome.result[
        "is_reconciled"
    ] is True

    reconciliation = real_outcome.result[
        "reconciliation"
    ]

    assert reconciliation[
        "calculated_closing_balance"
    ] == "586.71"

    assert reconciliation[
        "balance_difference"
    ] == "0.00"

    assert reconciliation[
        "matched_balance_count"
    ] == 21


def test_real_statement_safe_serialization(
    real_outcome: StatementProcessingOutcome,
) -> None:
    serialized = real_outcome.as_dict()

    assert serialized[
        "processing_status"
    ] == "review_required"

    assert serialized[
        "succeeded"
    ] is True

    assert serialized[
        "error"
    ] is None

    assert serialized[
        "result"
    ]["transaction_count"] == 21

    assert serialized[
        "extraction_routing"
    ]["route"] == "ocr"
