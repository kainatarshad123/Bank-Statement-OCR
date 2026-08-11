"""Tests for local processing-job state management."""

import pytest

from backend.app.services.processing_jobs import (
    clear_processing_jobs,
    create_processing_job,
    delete_processing_job,
    get_processing_job,
    update_processing_job,
)


@pytest.fixture(autouse=True)
def clear_jobs_before_and_after_test() -> None:
    clear_processing_jobs()
    yield
    clear_processing_jobs()


def test_processing_job_starts_queued() -> None:
    job = create_processing_job("statement-123")

    assert job.statement_id == "statement-123"
    assert job.status == "queued"
    assert job.error_code is None
    assert job.retryable is False


def test_processing_job_can_be_updated() -> None:
    create_processing_job("statement-processed")

    updated_job = update_processing_job(
        "statement-processed",
        status="processing",
    )

    assert updated_job.status == "processing"

    completed_job = update_processing_job(
        "statement-processed",
        status="completed",
    )

    assert completed_job.status == "completed"


def test_failed_job_preserves_safe_error_state() -> None:
    create_processing_job("statement-failed")

    failed_job = update_processing_job(
        "statement-failed",
        status="failed",
        error_code="invalid_pdf",
        retryable=False,
    )

    assert failed_job.status == "failed"
    assert failed_job.error_code == "invalid_pdf"
    assert failed_job.retryable is False


def test_missing_job_update_is_rejected() -> None:
    with pytest.raises(
        LookupError,
        match="Processing job not found",
    ):
        update_processing_job(
            "missing-statement",
            status="processing",
        )


def test_processing_job_can_be_deleted() -> None:
    create_processing_job("statement-delete")

    assert delete_processing_job("statement-delete") is True
    assert get_processing_job("statement-delete") is None
    assert delete_processing_job("statement-delete") is False