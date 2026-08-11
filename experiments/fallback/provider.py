from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable

from experiments.fallback.schema import (
    FallbackExtractionResult,
)


FallbackProviderErrorCode = Literal[
    "provider_not_configured",
    "unsupported_file_type",
    "request_failed",
    "provider_rejected",
    "invalid_provider_response",
    "rate_limited",
    "provider_timeout",
]


@dataclass(frozen=True)
class FallbackExtractionRequest:
    """
    Provider-neutral request for external statement extraction.

    This contains only information that can help an external provider
    extract the document.

    Recon remains responsible for normalization, validation,
    reconciliation, and the final processing decision.
    """

    statement_path: Path

    currency: str | None = None
    statement_year: int | None = None

    date_order: str = "MDY"
    language_hint: str | None = None

    def __post_init__(self) -> None:
        normalized_date_order = self.date_order.upper()

        if normalized_date_order not in {
            "MDY",
            "DMY",
            "YMD",
        }:
            raise ValueError(
                "date_order must be MDY, DMY, or YMD."
            )

        if self.statement_year is not None:
            if not 1900 <= self.statement_year <= 2200:
                raise ValueError(
                    "statement_year is outside the supported range."
                )

    @property
    def suffix(self) -> str:
        return self.statement_path.suffix.lower()


class FallbackProviderError(RuntimeError):
    """
    Stable internal error raised by external extraction providers.

    Raw vendor exceptions should be converted into this error before
    they reach the orchestration or public-safe pipeline.
    """

    def __init__(
        self,
        *,
        code: FallbackProviderErrorCode,
        message: str,
        provider: str,
        retryable: bool,
    ) -> None:
        super().__init__(message)

        if not message.strip():
            raise ValueError(
                "Fallback provider error message cannot be empty."
            )

        if not provider.strip():
            raise ValueError(
                "Fallback provider name cannot be empty."
            )

        self.code = code
        self.provider = provider
        self.retryable = retryable

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "message": str(self),
            "provider": self.provider,
            "retryable": self.retryable,
        }


@runtime_checkable
class FallbackProvider(Protocol):
    """
    Common interface implemented by every multilingual extraction provider.

    A provider extracts document information only.

    It must never decide:
        - whether accounting reconciles
        - final processing status
        - whether a statement is financially valid
    """

    @property
    def provider_name(self) -> str:
        """
        Stable provider identifier.

        Examples might eventually include:
            google_document_ai
            azure_document_intelligence
            aws_textract
            multimodal_llm
        """
        ...

    @property
    def model_name(self) -> str:
        """
        Provider-specific model, processor, or API version identifier.
        """
        ...

    def extract_statement(
        self,
        request: FallbackExtractionRequest,
    ) -> FallbackExtractionResult:
        """
        Extract metadata and raw transaction rows from one statement.

        Implementations must convert their vendor-specific response into
        FallbackExtractionResult before returning it.
        """
        ...


def validate_provider_result(
    provider: FallbackProvider,
    result: FallbackExtractionResult,
) -> None:
    """
    Perform basic contract validation after a provider call.

    Detailed financial validation is deliberately excluded here because
    that belongs to Recon's deterministic pipeline.
    """

    if not isinstance(
        result,
        FallbackExtractionResult,
    ):
        raise FallbackProviderError(
            code="invalid_provider_response",
            message=(
                "The fallback provider returned an unsupported "
                "result object."
            ),
            provider=provider.provider_name,
            retryable=False,
        )

    if not result.provider.strip():
        raise FallbackProviderError(
            code="invalid_provider_response",
            message=(
                "The fallback provider result did not identify "
                "its provider."
            ),
            provider=provider.provider_name,
            retryable=False,
        )

    if not result.provider_model.strip():
        raise FallbackProviderError(
            code="invalid_provider_response",
            message=(
                "The fallback provider result did not identify "
                "its model or processor."
            ),
            provider=provider.provider_name,
            retryable=False,
        )

    if result.transaction_count == 0:
        raise FallbackProviderError(
            code="invalid_provider_response",
            message=(
                "The fallback provider returned no transaction rows."
            ),
            provider=provider.provider_name,
            retryable=False,
        )