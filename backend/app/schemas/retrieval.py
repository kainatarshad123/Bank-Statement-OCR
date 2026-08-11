"""Schemas for retrieving uploaded statements and processed results."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class StatementMetadataResponse(BaseModel):
    """Public metadata for an uploaded statement."""

    statement_id: str
    original_filename: str
    stored_filename: str
    content_type: str
    file_size_bytes: int = Field(ge=0)
    sha256: str
    status: str
    uploaded_at: datetime
    has_result: bool


class StatementHistoryItem(BaseModel):
    """Summary information for one stored statement."""

    statement_id: str
    original_filename: str
    content_type: str
    file_size_bytes: int = Field(ge=0)

    status: str
    processing_status: str | None = None
    extraction_route: str | None = None

    transaction_count: int | None = Field(
        default=None,
        ge=0,
    )

    reconciliation_status: str | None = None

    warning_count: int = Field(
        default=0,
        ge=0,
    )

    error_code: str | None = None

    uploaded_at: datetime
    updated_at: datetime

    has_result: bool


class StatementHistoryResponse(BaseModel):
    """Paginated statement-history response."""

    statements: list[StatementHistoryItem]

    total: int = Field(
        ge=0,
    )

    limit: int = Field(
        ge=1,
    )

    offset: int = Field(
        ge=0,
    )


class StatementResultResponse(BaseModel):
    """Stored processing result for a statement."""

    statement_id: str
    processing_status: str
    result: dict[str, Any]


class StatementDeleteResponse(BaseModel):
    """Response returned after deleting a statement."""

    statement_id: str
    deleted: bool
    message: str