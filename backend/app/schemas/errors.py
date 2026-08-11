"""Public API error response schemas."""

from typing import Any

from pydantic import BaseModel, Field


class ApiErrorDetail(BaseModel):
    """Safe error information returned to API clients."""

    code: str = Field(
        description="Stable machine-readable error code.",
        examples=["internal_server_error"],
    )
    message: str = Field(
        description="Safe human-readable error message.",
        examples=["An unexpected error occurred."],
    )
    details: dict[str, Any] | None = Field(
        default=None,
        description="Optional safe structured error details.",
    )


class ApiErrorResponse(BaseModel):
    """Standard API error response envelope."""

    error: ApiErrorDetail