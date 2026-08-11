"""Schemas for bank-statement upload and storage responses."""

from datetime import datetime

from pydantic import BaseModel, Field


class StatementUploadResponse(BaseModel):
    """Response returned after a PDF is validated and stored."""

    statement_id: str = Field(
        description="Unique identifier assigned to the uploaded statement.",
    )
    original_filename: str = Field(
        description="Original client-provided filename.",
    )
    stored_filename: str = Field(
        description="Generated safe filename used for storage.",
    )
    content_type: str = Field(
        description="Validated MIME type.",
    )
    file_size_bytes: int = Field(
        ge=1,
        description="Stored file size in bytes.",
    )
    sha256: str = Field(
        min_length=64,
        max_length=64,
        description="SHA-256 hash of the uploaded PDF.",
    )
    status: str = Field(
        default="uploaded",
        description="Current statement lifecycle status.",
    )
    uploaded_at: datetime = Field(
        description="UTC timestamp for the completed upload.",
    )