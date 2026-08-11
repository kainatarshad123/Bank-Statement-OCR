"""Local synchronous processing-job status management."""

from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Literal


ProcessingJobStatus = Literal[
    "queued",
    "processing",
    "completed",
    "review_required",
    "failed",
]


@dataclass
class ProcessingJob:
    """Internal processing-job state."""

    statement_id: str
    status: ProcessingJobStatus
    created_at: datetime
    updated_at: datetime
    error_code: str | None = None
    retryable: bool = False


_jobs: dict[str, ProcessingJob] = {}
_jobs_lock = Lock()


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""

    return datetime.now(UTC)


def create_processing_job(statement_id: str) -> ProcessingJob:
    """Create or reset a queued processing job."""

    now = utc_now()

    job = ProcessingJob(
        statement_id=statement_id,
        status="queued",
        created_at=now,
        updated_at=now,
    )

    with _jobs_lock:
        _jobs[statement_id] = job

    return job


def get_processing_job(
    statement_id: str,
) -> ProcessingJob | None:
    """Return a processing job when one exists."""

    with _jobs_lock:
        return _jobs.get(statement_id)


def update_processing_job(
    statement_id: str,
    *,
    status: ProcessingJobStatus,
    error_code: str | None = None,
    retryable: bool = False,
) -> ProcessingJob:
    """Update an existing processing job."""

    with _jobs_lock:
        job = _jobs.get(statement_id)

        if job is None:
            raise LookupError("Processing job not found.")

        job.status = status
        job.updated_at = utc_now()
        job.error_code = error_code
        job.retryable = retryable

        return job


def delete_processing_job(statement_id: str) -> bool:
    """Delete a processing job."""

    with _jobs_lock:
        return _jobs.pop(statement_id, None) is not None


def clear_processing_jobs() -> None:
    """Clear all jobs. Intended for isolated tests."""

    with _jobs_lock:
        _jobs.clear()