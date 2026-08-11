"""Tests for statement-processing status endpoints."""

from datetime import UTC, datetime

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


def test_status_endpoint_returns_processing_job() -> None:
    create_processing_job("statement-status")

    update_processing_job(
        "statement-status",
        status="processing",
    )

    response = client.get(
        "/api/statements/statement-status/status"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == "statement-status"
    assert body["status"] == "processing"
    assert body["error_code"] is None
    assert body["retryable"] is False


def test_status_endpoint_returns_failed_job() -> None:
    create_processing_job("statement-failed")

    update_processing_job(
        "statement-failed",
        status="failed",
        error_code="invalid_pdf",
        retryable=False,
    )

    response = client.get(
        "/api/statements/statement-failed/status"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "failed"
    assert body["error_code"] == "invalid_pdf"
    assert body["retryable"] is False


def test_missing_processing_job_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        statement_routes,
        "get_statement_record",
        lambda database, statement_id: None,
    )

    response = client.get(
        "/api/statements/missing-status/status"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Processing job not found."
    )


def test_job_response_contains_timestamps() -> None:
    job = create_processing_job("statement-time")

    assert isinstance(job.created_at, datetime)
    assert job.created_at.tzinfo == UTC

    response = client.get(
        "/api/statements/statement-time/status"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["created_at"] is not None
    assert body["updated_at"] is not None