"""Schemas for statement-processing job status."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


ProcessingJobStatus = Literal[
    "queued",
    "processing",
    "completed",
    "review_required",
    "failed",
]


class ProcessingJobResponse(BaseModel):
    """Public processing-job status."""

    statement_id: str
    status: ProcessingJobStatus
    created_at: datetime
    updated_at: datetime
    error_code: str | None = None
    retryable: bool = False