"""Regression tests for transaction-correction API routes."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import statements as statements_routes
from backend.app.main import app
from backend.app.services.processing_jobs import (
    clear_processing_jobs,
    get_processing_job,
)


client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_jobs_before_and_after_test() -> None:
    clear_processing_jobs()
    yield
    clear_processing_jobs()


class FakeDatabaseSession:
    """Minimal context-manager replacement for SessionLocal."""

    def __enter__(self) -> "FakeDatabaseSession":
        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> bool:
        return False


def test_correction_recreates_missing_job_after_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A persisted statement must remain correctable after an app restart.

    Processing jobs are in-memory, so the route must recreate the job
    when persistent statement data exists but no job entry remains.
    """

    statement_id = "statement-restart-test"

    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
        },
    }

    corrected_transaction = {
        "transaction_index": 25,
        "transaction_date": "2026-08-13",
        "description": "Test transaction",
        "transaction_type": "debit",
        "amount": "1450.00",
        "debit": "1450.00",
        "credit": None,
        "balance": "789100.00",
        "currency": "GBP",
    }

    updated_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "reconciliation": {
                "status": "reconciled",
                "is_reconciled": True,
            },
        },
        "warnings": [
            "bank_name_missing",
        ],
    }

    monkeypatch.setattr(
        statements_routes,
        "SessionLocal",
        FakeDatabaseSession,
    )

    monkeypatch.setattr(
        statements_routes,
        "get_statement_record",
        lambda database, requested_statement_id: (
            fake_record
            if requested_statement_id == statement_id
            else None
        ),
    )

    monkeypatch.setattr(
        statements_routes,
        "load_database_result",
        lambda record: stored_response,
    )

    def fake_apply_transaction_correction(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
        list[str],
    ]:
        assert kwargs["statement_id"] == statement_id
        assert kwargs["transaction_index"] == 25

        return (
            updated_response,
            corrected_transaction,
            ["transaction_date"],
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_correction",
        fake_apply_transaction_correction,
    )

    monkeypatch.setattr(
        statements_routes,
        "_persist_processing_response",
        lambda statement_id, response_data: None,
    )

    # Simulate a backend restart:
    # persistent statement exists, but memory-based job does not.
    assert get_processing_job(statement_id) is None

    response = client.patch(
        (
            f"/api/statements/{statement_id}"
            "/transactions/25"
        ),
        json={
            "transaction_date": "2026-08-13",
            "reason": (
                "Corrected from source date "
                "13/08/2026."
            ),
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == statement_id
    assert body["transaction_index"] == 25
    assert body["corrected_fields"] == [
        "transaction_date"
    ]

    assert (
        body["processing_status"]
        == "review_required"
    )

    assert (
        body["reconciliation_status"]
        == "reconciled"
    )

    recreated_job = get_processing_job(
        statement_id
    )

    assert recreated_job is not None

    assert (
        recreated_job.status
        == "review_required"
    )