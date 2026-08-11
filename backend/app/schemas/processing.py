"""Schemas for bank-statement processing requests and responses."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class StatementProcessingRequest(BaseModel):
    """Optional controls supplied when processing an uploaded statement."""

    currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
        description="Optional three-letter currency code.",
        examples=["GBP"],
    )
    statement_year: int | None = Field(
        default=None,
        ge=1900,
        le=2200,
        description="Optional year used to resolve incomplete statement dates.",
    )


class PipelineErrorResponse(BaseModel):
    """Safe pipeline failure information."""

    code: str
    message: str
    exception_type: str | None = None
    retryable: bool = False


class StatementProcessingResponse(BaseModel):
    """Public response returned after statement processing."""

    statement_id: str
    processing_status: Literal[
        "completed",
        "review_required",
        "failed",
    ]
    succeeded: bool
    result: dict[str, Any] | None = None
    extraction_routing: dict[str, Any] | None = None
    error: PipelineErrorResponse | None = None
    warnings: list[str] = Field(default_factory=list)