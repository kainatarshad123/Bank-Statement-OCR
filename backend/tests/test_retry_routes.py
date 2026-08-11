"""Tests for processing retry routes."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import statements as statement_routes
from backend.app.main import app
from backend.app.services.processing_jobs import (
    clear_processing_jobs,
    create_processing_job,
    update_processing_job,
)


client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_jobs() -> None:
    clear_processing_jobs()
    yield
    clear_processing_jobs()


def test_missing_statement_cannot_be_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        statement_routes,
        "get_statement_record",
        lambda database, statement_id: None,
    )

    response = client.post(
        "/api/statements/missing-statement/retry",
        json={},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Statement not found."


def test_non_failed_statement_cannot_be_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_record = SimpleNamespace(
        processing_status="completed",
    )

    monkeypatch.setattr(
        statement_routes,
        "get_statement_record",
        lambda database, statement_id: fake_record,
    )

    response = client.post(
        "/api/statements/completed-statement/retry",
        json={},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Only failed processing jobs can be retried."
    )


def test_failed_job_reaches_retry_processing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statement_id = "failed-statement"

    create_processing_job(statement_id)

    update_processing_job(
        statement_id,
        status="failed",
        error_code="temporary_failure",
        retryable=True,
    )

    fake_record = SimpleNamespace(
        processing_status="failed",
    )

    expected_response = {
        "statement_id": statement_id,
        "processing_status": "completed",
        "succeeded": True,
        "result": {},
        "extraction_routing": None,
        "error": None,
        "warnings": [],
    }

    monkeypatch.setattr(
        statement_routes,
        "get_statement_record",
        lambda database, requested_id: fake_record,
    )

    monkeypatch.setattr(
        statement_routes,
        "_run_statement_processing",
        lambda requested_id, request: expected_response,
    )

    response = client.post(
        f"/api/statements/{statement_id}/retry",
        json={},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == statement_id
    assert body["processing_status"] == "completed"
    assert body["succeeded"] is True