"""Backend wrapper around the validated statement-processing pipeline."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import ResourceNotFoundError
from backend.app.schemas.processing import (
    PipelineErrorResponse,
    StatementProcessingResponse,
)
from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


def _resolve_uploaded_statement_path(
    statement_id: str,
    settings: Settings,
) -> Path:
    """Resolve one uploaded PDF/image statement by generated identifier."""

    candidates = [
        settings.upload_directory / f"{statement_id}{suffix}"
        for suffix in sorted(settings.statement_extensions)
    ]

    matches = [
        candidate
        for candidate in candidates
        if candidate.is_file()
    ]

    if not matches:
        raise ResourceNotFoundError(
            code="statement_not_found",
            message="The requested uploaded statement was not found.",
            details={"statement_id": statement_id},
        )

    if len(matches) > 1:
        raise RuntimeError(
            "Multiple stored files exist for the same statement identifier."
        )

    return matches[0]


def process_uploaded_statement(
    *,
    statement_id: str,
    settings: Settings,
    currency: str | None = None,
    statement_year: int | None = None,
) -> StatementProcessingResponse:
    """Process a previously uploaded PDF/image through the safe pipeline."""

    stored_path = _resolve_uploaded_statement_path(
        statement_id,
        settings,
    )

    outcome = process_statement_safely(
        stored_path,
        currency=currency,
        statement_year=statement_year,
    )

    public_result = _to_public_data(outcome.result)
    public_routing = _to_public_data(outcome.extraction_routing)
    public_error = _build_public_error(outcome.error)

    processing_status = _enum_or_value(outcome.processing_status)

    return StatementProcessingResponse(
        statement_id=statement_id,
        processing_status=processing_status,
        succeeded=bool(outcome.succeeded),
        result=public_result,
        extraction_routing=public_routing,
        error=public_error,
        warnings=list(outcome.warnings or []),
    )


def _build_public_error(error: Any) -> PipelineErrorResponse | None:
    """Convert an internal pipeline error into a safe public schema."""

    if error is None:
        return None

    error_data = _to_public_data(error)

    if not isinstance(error_data, dict):
        return PipelineErrorResponse(
            code="processing_failed",
            message="The statement could not be processed.",
        )

    return PipelineErrorResponse(
        code=str(error_data.get("code", "processing_failed")),
        message=str(
            error_data.get(
                "message",
                "The statement could not be processed.",
            )
        ),
        exception_type=_optional_string(
            error_data.get("exception_type")
        ),
        retryable=bool(error_data.get("retryable", False)),
    )


def _to_public_data(value: Any) -> Any:
    """Convert pipeline objects into JSON-safe data and remove private paths."""

    if value is None:
        return None

    if is_dataclass(value) and not isinstance(value, type):
        return _to_public_data(asdict(value))

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, Path):
        return value.name

    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}

        for key, item in value.items():
            key_text = str(key)

            if key_text in {
                "source_path",
                "stored_path",
                "local_path",
                "absolute_path",
                "traceback",
            }:
                continue

            sanitized[key_text] = _to_public_data(item)

        return sanitized

    if isinstance(value, (list, tuple, set)):
        return [_to_public_data(item) for item in value]

    if hasattr(value, "model_dump"):
        return _to_public_data(value.model_dump())

    if hasattr(value, "to_dict"):
        return _to_public_data(value.to_dict())

    if hasattr(value, "__dict__"):
        return _to_public_data(vars(value))

    return value


def _enum_or_value(value: Any) -> str:
    """Return an enum value or plain string."""

    if isinstance(value, Enum):
        return str(value.value)

    return str(value)


def _optional_string(value: Any) -> str | None:
    """Return a string only when a value exists."""

    if value is None:
        return None

    return str(value)
