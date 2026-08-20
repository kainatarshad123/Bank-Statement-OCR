from __future__ import annotations

import logging

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from experiments.fallback.provider import (
    FallbackProvider,
    FallbackProviderError,
)
from experiments.pipeline.process_statement_with_fallback import (
    StatementFallbackRoutingDecision,
    process_statement_with_fallback,
)

logger = logging.getLogger(__name__)


ErrorCode = Literal[
    "statement_not_found",
    "invalid_file_type",
    "invalid_pdf",
    "invalid_image",
    "password_protected_pdf",
    "extraction_failed",
    "fallback_not_configured",
    "fallback_rate_limited",
    "fallback_timeout",
    "fallback_rejected",
    "fallback_invalid_response",
    "fallback_unavailable",
    "processing_failed",
]


@dataclass(frozen=True)
class PipelineError:
    """
    Safe public description of a statement-processing failure.

    Internal exception details are reduced to an exception type. Full local
    paths, private document contents, API credentials, provider response
    payloads, and traceback data are not exposed.
    """

    code: ErrorCode
    message: str
    exception_type: str | None = None
    retryable: bool = False

    def __post_init__(self) -> None:
        allowed_codes = {
            "statement_not_found",
            "invalid_file_type",
            "invalid_pdf",
            "invalid_image",
            "password_protected_pdf",
            "extraction_failed",
            "fallback_not_configured",
            "fallback_rate_limited",
            "fallback_timeout",
            "fallback_rejected",
            "fallback_invalid_response",
            "fallback_unavailable",
            "processing_failed",
        }

        if self.code not in allowed_codes:
            raise ValueError(
                "Unsupported pipeline error code."
            )

        if not self.message.strip():
            raise ValueError(
                "Pipeline error message cannot be empty."
            )

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "exception_type": self.exception_type,
            "retryable": self.retryable,
        }


@dataclass
class StatementProcessingOutcome:
    """
    JSON-compatible result returned by the safe processing entry point.
    """

    processing_status: Literal[
        "completed",
        "review_required",
        "failed",
    ]
    result: dict[str, Any] | None = None
    extraction_routing: dict[str, Any] | None = None
    error: PipelineError | None = None
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        allowed_statuses = {
            "completed",
            "review_required",
            "failed",
        }

        if self.processing_status not in allowed_statuses:
            raise ValueError(
                "Invalid processing status."
            )

        if self.processing_status == "failed":
            if self.error is None:
                raise ValueError(
                    "A failed processing outcome requires an error."
                )

            if self.result is not None:
                raise ValueError(
                    "A failed processing outcome cannot contain a result."
                )

        elif self.error is not None:
            raise ValueError(
                "A successful processing outcome cannot contain an error."
            )

    @property
    def succeeded(self) -> bool:
        return self.processing_status != "failed"

    def as_dict(self) -> dict[str, Any]:
        return {
            "processing_status": self.processing_status,
            "succeeded": self.succeeded,
            "result": self.result,
            "extraction_routing": self.extraction_routing,
            "error": (
                self.error.as_dict()
                if self.error is not None
                else None
            ),
            "warnings": list(self.warnings),
        }


def _classify_fallback_provider_error(
    error: FallbackProviderError,
) -> PipelineError:
    """
    Convert Recon's provider-neutral fallback error contract into stable
    public pipeline errors.

    The provider's raw exception text is deliberately not returned.
    """

    exception_type = type(error).__name__

    if error.code == "provider_not_configured":
        return PipelineError(
            code="fallback_not_configured",
            message=(
                "Multilingual fallback extraction is not configured."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    if error.code == "rate_limited":
        return PipelineError(
            code="fallback_rate_limited",
            message=(
                "Multilingual fallback extraction is temporarily "
                "rate limited."
            ),
            exception_type=exception_type,
            retryable=True,
        )

    if error.code == "provider_timeout":
        return PipelineError(
            code="fallback_timeout",
            message=(
                "Multilingual fallback extraction timed out."
            ),
            exception_type=exception_type,
            retryable=True,
        )

    if error.code == "provider_rejected":
        return PipelineError(
            code="fallback_rejected",
            message=(
                "The multilingual fallback service rejected the "
                "extraction request."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    if error.code == "invalid_provider_response":
        return PipelineError(
            code="fallback_invalid_response",
            message=(
                "The multilingual fallback service returned an "
                "invalid extraction result."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    if error.code == "unsupported_file_type":
        return PipelineError(
            code="invalid_file_type",
            message=(
                "The uploaded file must be a PDF or supported "
                "statement image."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    return PipelineError(
        code="fallback_unavailable",
        message=(
            "Multilingual fallback extraction is temporarily "
            "unavailable."
        ),
        exception_type=exception_type,
        retryable=bool(error.retryable),
    )


def _classify_pipeline_exception(
    error: Exception,
    *,
    statement_path: str | Path | None = None,
) -> PipelineError:
    """
    Convert internal exceptions into stable public error codes.

    ``statement_path`` is optional so existing direct callers of this helper
    remain compatible. When supplied, it allows missing/corrupt image inputs
    to receive image-appropriate public messages without changing the
    established PDF error behavior.
    """

    if isinstance(
        error,
        FallbackProviderError,
    ):
        return _classify_fallback_provider_error(
            error
        )

    exception_type = type(error).__name__
    message_lower = str(error).lower()

    suffix = ""
    if statement_path is not None:
        suffix = Path(
            statement_path
        ).suffix.lower()

    if isinstance(
        error,
        FileNotFoundError,
    ):
        if suffix == ".pdf":
            message = (
                "The selected statement PDF could not be found."
            )
        elif suffix in {
            ".png",
            ".jpg",
            ".jpeg",
            ".tif",
            ".tiff",
        }:
            message = (
                "The selected statement image could not be found."
            )
        else:
            message = (
                "The selected statement file could not be found."
            )

        return PipelineError(
            code="statement_not_found",
            message=message,
            exception_type=exception_type,
            retryable=False,
        )

    if (
        isinstance(
            error,
            ValueError,
        )
        and (
            "must be a pdf" in message_lower
            or "unsupported statement input type" in message_lower
            or "supported image file" in message_lower
        )
    ):
        return PipelineError(
            code="invalid_file_type",
            message=(
                "The uploaded file must be a PDF or supported "
                "statement image."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    if (
        "password" in message_lower
        or "encrypted" in message_lower
        or "authentication" in message_lower
    ):
        return PipelineError(
            code="password_protected_pdf",
            message=(
                "The PDF is password protected and cannot "
                "be processed without access."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    invalid_image_markers = (
        "unable to read statement image",
        "contains no readable frames",
        "image page has invalid dimensions",
        "unsupported statement image type",
    )

    if any(
        marker in message_lower
        for marker in invalid_image_markers
    ):
        return PipelineError(
            code="invalid_image",
            message=(
                "The uploaded image is empty, damaged, "
                "or not a readable statement image."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    invalid_pdf_markers = {
        "filedataerror",
        "fzerrorformat",
        "emptyfileerror",
    }

    if (
        exception_type.lower()
        in invalid_pdf_markers
        or "failed to open file"
        in message_lower
        or "no objects found"
        in message_lower
        or "cannot open empty"
        in message_lower
        or "invalid pdf"
        in message_lower
        or "unable to read pdf file"
        in message_lower
    ):
        return PipelineError(
            code="invalid_pdf",
            message=(
                "The uploaded PDF is empty, damaged, "
                "or not a valid PDF document."
            ),
            exception_type=exception_type,
            retryable=False,
        )

    extraction_markers = (
        "tesseract",
        "ocr",
        "render",
        "pixmap",
        "extraction produced no",
        "no reconstructed lines",
    )

    if any(
        marker in message_lower
        or marker in exception_type.lower()
        for marker in extraction_markers
    ):
        return PipelineError(
            code="extraction_failed",
            message=(
                "Text extraction failed while processing "
                "the statement."
            ),
            exception_type=exception_type,
            retryable=True,
        )

    return PipelineError(
        code="processing_failed",
        message=(
            "The statement could not be processed because "
            "of an unexpected pipeline error."
        ),
        exception_type=exception_type,
        retryable=True,
    )


def _public_routing_payload(
    routing: StatementFallbackRoutingDecision,
) -> dict[str, Any]:
    """
    Preserve the established top-level deterministic routing fields while
    adding fallback information.

    This avoids forcing existing API/frontend consumers to move fields such
    as ``route`` and ``reason`` under a new nested object.
    """

    routing_payload = routing.as_dict()

    deterministic = routing_payload.get(
        "deterministic_routing"
    )

    if isinstance(
        deterministic,
        dict,
    ):
        public_payload = dict(
            deterministic
        )
    else:
        public_payload = {}

    public_payload["fallback"] = {
        "decision": routing_payload.get(
            "fallback_decision"
        ),
        "enabled": routing_payload.get(
            "fallback_enabled"
        ),
        "used": routing_payload.get(
            "fallback_used"
        ),
        "provider": routing_payload.get(
            "provider"
        ),
        "provider_model": routing_payload.get(
            "provider_model"
        ),
        "detected_language": routing_payload.get(
            "detected_language"
        ),
        "detected_language_confidence": (
            routing_payload.get(
                "detected_language_confidence"
            )
        ),
        "provider_confidence": routing_payload.get(
            "provider_confidence"
        ),
    }

    return public_payload


def process_statement_safely(
    pdf_path: str | Path,
    *,
    currency: str | None = None,
    statement_year: int | None = None,
    date_order: str = "MDY",
    tenant_id: str = "tenant_01",
    dpi: int = 300,
    language: str = "eng",
    page_segmentation_mode: int = 6,
    minimum_ocr_confidence: float = 0.20,
    pipeline_version: str = "0.7.0",
    enable_fallback: bool = True,
    language_hint: str | None = None,
    fallback_provider: FallbackProvider | None = None,
) -> StatementProcessingOutcome:
    """
    Run deterministic PDF/image statement processing first, use the
    multilingual fallback only when Recon's fallback policy requires it,
    and never expose raw internal/provider exceptions to callers.

    ``fallback_provider`` exists primarily for dependency injection and
    testing. Normal production callers leave it as ``None``.
    """

    try:
        result, routing = (
            process_statement_with_fallback(
                pdf_path,
                currency=currency,
                statement_year=statement_year,
                tenant_id=tenant_id,
                dpi=dpi,
                language=language,
                date_order=date_order,
                page_segmentation_mode=page_segmentation_mode,
                minimum_ocr_confidence=minimum_ocr_confidence,
                pipeline_version=pipeline_version,
                enable_fallback=enable_fallback,
                language_hint=language_hint,
                fallback_provider=fallback_provider,
            )
        )
    except Exception as error:
        logger.exception(
            "Unexpected exception while processing statement."
        )

        classified_error = (
            _classify_pipeline_exception(
                error,
                statement_path=pdf_path,
            )
        )

        return StatementProcessingOutcome(
            processing_status="failed",
            result=None,
            extraction_routing=None,
            error=classified_error,
            warnings=[
                classified_error.code,
            ],
        )

    return StatementProcessingOutcome(
        processing_status=(
            result.processing_status
        ),
        result=result.as_dict(),
        extraction_routing=(
            _public_routing_payload(
                routing
            )
        ),
        error=None,
        warnings=list(
            result.warnings
        ),
    )