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


def test_addition_route_persists_and_returns_created_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful manual addition must persist and return HTTP 201."""

    statement_id = "statement-add-test"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
        },
    }

    added_transaction = {
        "transaction_index": 3,
        "transaction_date": "2026-08-03",
        "description": "Manual adjustment",
        "transaction_type": "credit",
        "amount": "25.00",
        "debit": None,
        "credit": "25.00",
        "balance": "975.00",
        "currency": "USD",
        "source": {
            "page_number": 0,
            "bounding_box": {
                "x0": 0.0,
                "y0": 0.0,
                "x1": 0.0,
                "y1": 0.0,
                "page_width": 0.0,
                "page_height": 0.0,
                "coordinate_origin": "manual",
            },
            "extraction_method": "manual",
            "source_text": "Manually added by reviewer.",
            "confidence": 1.0,
        },
        "raw_date": None,
        "raw_description": None,
        "raw_amount": None,
        "confidence": 1.0,
        "status": "valid",
        "warnings": [],
    }

    updated_response = {
        "statement_id": statement_id,
        "processing_status": "completed",
        "succeeded": True,
        "result": {
            "reconciliation": {
                "status": "reconciled",
                "is_reconciled": True,
            },
        },
        "warnings": [],
    }

    persisted: list[
        tuple[str, dict[str, Any]]
    ] = []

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

    def fake_apply_transaction_addition(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
    ]:
        assert kwargs["statement_id"] == statement_id

        addition = kwargs["addition"]

        assert (
            addition.transaction_date
            == "2026-08-03"
        )
        assert (
            addition.description
            == "Manual adjustment"
        )
        assert addition.credit == "25.00"
        assert addition.debit is None
        assert addition.balance == "975.00"
        assert (
            addition.insert_after_transaction_index
            == 2
        )

        return (
            updated_response,
            added_transaction,
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_addition",
        fake_apply_transaction_addition,
    )

    def fake_persist(
        requested_statement_id: str,
        response_data: dict[str, Any],
    ) -> None:
        persisted.append(
            (
                requested_statement_id,
                response_data,
            )
        )

    monkeypatch.setattr(
        statements_routes,
        "_persist_processing_response",
        fake_persist,
    )

    response = client.post(
        f"/api/statements/{statement_id}/transactions",
        json={
            "transaction_date": "2026-08-03",
            "description": "Manual adjustment",
            "credit": "25.00",
            "balance": "975.00",
            "insert_after_transaction_index": 2,
            "reason": "Missing from extraction.",
        },
    )

    assert response.status_code == 201

    body = response.json()

    assert body["statement_id"] == statement_id
    assert body["transaction_index"] == 3
    assert body["processing_status"] == "completed"
    assert (
        body["reconciliation_status"]
        == "reconciled"
    )
    assert (
        body["transaction"]["description"]
        == "Manual adjustment"
    )
    assert (
        body["transaction"]["source"][
            "extraction_method"
        ]
        == "manual"
    )

    assert persisted == [
        (
            statement_id,
            updated_response,
        )
    ]


def test_addition_recreates_missing_job_after_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A persisted statement must remain addable after an app restart.

    The route recreates the in-memory processing job from the new
    processing status after the manual transaction is persisted.
    """

    statement_id = "statement-add-restart"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
        },
    }

    added_transaction = {
        "transaction_index": 1,
        "transaction_date": "2026-08-01",
        "description": "Opening manual credit",
        "transaction_type": "credit",
        "amount": "50.00",
        "debit": None,
        "credit": "50.00",
        "balance": "1050.00",
        "currency": "USD",
    }

    updated_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "reconciliation": {
                "status": "not_reconciled",
            },
        },
        "warnings": [
            "statement_closing_balance_mismatch",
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

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_addition",
        lambda **kwargs: (
            updated_response,
            added_transaction,
        ),
    )

    monkeypatch.setattr(
        statements_routes,
        "_persist_processing_response",
        lambda statement_id, response_data: None,
    )

    assert get_processing_job(statement_id) is None

    response = client.post(
        f"/api/statements/{statement_id}/transactions",
        json={
            "transaction_date": "2026-08-01",
            "description": "Opening manual credit",
            "credit": "50.00",
            "balance": "1050.00",
            "insert_after_transaction_index": 0,
        },
    )

    assert response.status_code == 201

    recreated_job = get_processing_job(
        statement_id
    )

    assert recreated_job is not None

    assert (
        recreated_job.status
        == "review_required"
    )


def test_addition_missing_statement_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Adding to an unknown statement must return HTTP 404."""

    monkeypatch.setattr(
        statements_routes,
        "SessionLocal",
        FakeDatabaseSession,
    )

    monkeypatch.setattr(
        statements_routes,
        "get_statement_record",
        lambda database, statement_id: None,
    )

    response = client.post(
        "/api/statements/missing-statement/transactions",
        json={
            "transaction_date": "2026-08-03",
            "description": "Manual debit",
            "debit": "10.00",
        },
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Statement not found."
    }


def test_addition_unprocessed_statement_returns_409(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A statement without a processed canonical result cannot be mutated."""

    statement_id = "statement-not-processed"
    fake_record = object()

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
        lambda record: None,
    )

    monkeypatch.setattr(
        statements_routes,
        "load_statement_result",
        lambda requested_statement_id: None,
    )

    response = client.post(
        f"/api/statements/{statement_id}/transactions",
        json={
            "transaction_date": "2026-08-03",
            "description": "Manual debit",
            "debit": "10.00",
        },
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": (
            "The statement has not been processed yet."
        )
    }


def test_addition_missing_anchor_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An insertion anchor that does not exist must map to HTTP 404."""

    statement_id = "statement-anchor-test"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
        },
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

    def raise_missing_anchor(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
    ]:
        raise LookupError(
            "Insertion anchor transaction was not found."
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_addition",
        raise_missing_anchor,
    )

    response = client.post(
        f"/api/statements/{statement_id}/transactions",
        json={
            "transaction_date": "2026-08-03",
            "description": "Missing transaction",
            "debit": "10.00",
            "insert_after_transaction_index": 999,
        },
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": (
            "Insertion anchor transaction was not found."
        )
    }


def test_addition_service_validation_error_returns_422(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Service-level canonical validation errors must map to HTTP 422."""

    statement_id = "statement-validation-test"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
        },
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

    def raise_validation_error(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
    ]:
        raise ValueError(
            "transaction_date must use YYYY-MM-DD format."
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_addition",
        raise_validation_error,
    )

    response = client.post(
        f"/api/statements/{statement_id}/transactions",
        json={
            "transaction_date": "03/08/2026",
            "description": "Invalid date",
            "debit": "10.00",
        },
    )

    assert response.status_code == 422

    assert response.json() == {
        "detail": (
            "transaction_date must use YYYY-MM-DD format."
        )
    }


def test_addition_request_validation_rejects_debit_and_credit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FastAPI/Pydantic must reject an ambiguous debit-and-credit payload."""

    statement_id = "statement-schema-validation"

    response = client.post(
        f"/api/statements/{statement_id}/transactions",
        json={
            "transaction_date": "2026-08-03",
            "description": "Invalid transaction",
            "debit": "10.00",
            "credit": "10.00",
        },
    )

    assert response.status_code == 422

def test_deletion_route_persists_and_returns_deleted_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful deletion must persist and return HTTP 200."""

    statement_id = "statement-delete-test"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [
                {
                    "transaction_index": 2,
                    "description": "Duplicate refund",
                },
            ],
        },
    }

    deleted_transaction = {
        "transaction_index": 2,
        "transaction_date": "2026-08-02",
        "description": "Duplicate refund",
        "transaction_type": "credit",
        "amount": "50.00",
        "debit": None,
        "credit": "50.00",
        "balance": "950.00",
        "currency": "USD",
        "source": {
            "page_number": 2,
            "bounding_box": {
                "x0": 10.0,
                "y0": 20.0,
                "x1": 200.0,
                "y1": 40.0,
                "page_width": 612.0,
                "page_height": 792.0,
                "coordinate_origin": "top-left",
            },
            "extraction_method": "native_text",
            "source_text": "Duplicate refund",
            "confidence": 0.95,
        },
    }

    updated_response = {
        "statement_id": statement_id,
        "processing_status": "completed",
        "succeeded": True,
        "result": {
            "transactions": [
                {
                    "transaction_index": 1,
                    "description": "Utility payment",
                },
            ],
            "transaction_count": 1,
            "reconciliation": {
                "status": "reconciled",
                "is_reconciled": True,
            },
        },
        "warnings": [],
    }

    persisted: list[
        tuple[str, dict[str, Any]]
    ] = []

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

    def fake_apply_transaction_deletion(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
    ]:
        assert kwargs["statement_id"] == statement_id
        assert kwargs["transaction_index"] == 2

        deletion = kwargs["deletion"]

        assert (
            deletion.reason
            == "Reviewer confirmed duplicate."
        )

        return (
            updated_response,
            deleted_transaction,
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_deletion",
        fake_apply_transaction_deletion,
    )

    def fake_persist(
        requested_statement_id: str,
        response_data: dict[str, Any],
    ) -> None:
        persisted.append(
            (
                requested_statement_id,
                response_data,
            )
        )

    monkeypatch.setattr(
        statements_routes,
        "_persist_processing_response",
        fake_persist,
    )

    response = client.request(
        "DELETE",
        (
            f"/api/statements/{statement_id}"
            "/transactions/2"
        ),
        json={
            "reason": "Reviewer confirmed duplicate.",
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == statement_id

    assert (
        body["deleted_transaction_index"]
        == 2
    )

    assert (
        body["remaining_transaction_count"]
        == 1
    )

    assert (
        body["processing_status"]
        == "completed"
    )

    assert (
        body["reconciliation_status"]
        == "reconciled"
    )

    assert (
        body["deleted_transaction"]["description"]
        == "Duplicate refund"
    )

    assert persisted == [
        (
            statement_id,
            updated_response,
        )
    ]


def test_deletion_recreates_missing_job_after_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A persisted statement must remain deletable after an app restart.

    The route recreates the in-memory processing job after the updated
    canonical result has been persisted.
    """

    statement_id = "statement-delete-restart"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [
                {
                    "transaction_index": 1,
                    "description": "Duplicate transaction",
                },
            ],
        },
    }

    deleted_transaction = {
        "transaction_index": 1,
        "description": "Duplicate transaction",
    }

    updated_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
            "transaction_count": 0,
            "reconciliation": {
                "status": "not_reconciled",
            },
        },
        "warnings": [
            "statement_closing_balance_mismatch",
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

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_deletion",
        lambda **kwargs: (
            updated_response,
            deleted_transaction,
        ),
    )

    monkeypatch.setattr(
        statements_routes,
        "_persist_processing_response",
        lambda statement_id, response_data: None,
    )

    assert get_processing_job(statement_id) is None

    response = client.request(
        "DELETE",
        (
            f"/api/statements/{statement_id}"
            "/transactions/1"
        ),
        json={},
    )

    assert response.status_code == 200

    recreated_job = get_processing_job(
        statement_id
    )

    assert recreated_job is not None

    assert (
        recreated_job.status
        == "review_required"
    )


def test_deletion_missing_statement_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deleting from an unknown statement must return HTTP 404."""

    monkeypatch.setattr(
        statements_routes,
        "SessionLocal",
        FakeDatabaseSession,
    )

    monkeypatch.setattr(
        statements_routes,
        "get_statement_record",
        lambda database, statement_id: None,
    )

    response = client.request(
        "DELETE",
        (
            "/api/statements/missing-statement"
            "/transactions/1"
        ),
        json={},
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Statement not found."
    }


def test_deletion_unprocessed_statement_returns_409(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A statement without a processed canonical result cannot be mutated."""

    statement_id = "statement-delete-unprocessed"
    fake_record = object()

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
        lambda record: None,
    )

    monkeypatch.setattr(
        statements_routes,
        "load_statement_result",
        lambda requested_statement_id: None,
    )

    response = client.request(
        "DELETE",
        (
            f"/api/statements/{statement_id}"
            "/transactions/1"
        ),
        json={},
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": (
            "The statement has not been processed yet."
        )
    }


def test_deletion_missing_transaction_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing canonical transaction must map to HTTP 404."""

    statement_id = "statement-delete-missing-row"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [],
        },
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

    def raise_missing_transaction(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
    ]:
        raise LookupError(
            "Transaction was not found."
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_deletion",
        raise_missing_transaction,
    )

    response = client.request(
        "DELETE",
        (
            f"/api/statements/{statement_id}"
            "/transactions/999"
        ),
        json={},
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Transaction was not found."
    }


def test_deletion_invalid_transaction_index_returns_422() -> None:
    """Transaction indexes below one must be rejected before persistence."""

    response = client.request(
        "DELETE",
        (
            "/api/statements/statement-delete-index"
            "/transactions/0"
        ),
        json={},
    )

    assert response.status_code == 422

    assert response.json() == {
        "detail": "transaction_index must be at least 1."
    }


def test_deletion_service_validation_error_returns_422(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Service-level deletion validation errors must map to HTTP 422."""

    statement_id = "statement-delete-validation"
    fake_record = object()

    stored_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "transactions": [
                {
                    "transaction_index": 1,
                },
            ],
        },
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

    def raise_validation_error(
        **kwargs: Any,
    ) -> tuple[
        dict[str, Any],
        dict[str, Any],
    ]:
        raise ValueError(
            "Stored transaction data has an invalid structure."
        )

    monkeypatch.setattr(
        statements_routes,
        "apply_transaction_deletion",
        raise_validation_error,
    )

    response = client.request(
        "DELETE",
        (
            f"/api/statements/{statement_id}"
            "/transactions/1"
        ),
        json={},
    )

    assert response.status_code == 422

    assert response.json() == {
        "detail": (
            "Stored transaction data has an invalid structure."
        )
    }

