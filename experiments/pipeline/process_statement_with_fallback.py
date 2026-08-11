from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from experiments.fallback.decision import (
    FallbackDecision,
    evaluate_fallback_need,
)
from experiments.fallback.provider import (
    FallbackExtractionRequest,
    FallbackProvider,
    validate_provider_result,
)
from experiments.pipeline.process_statement import (
    _collect_warnings,
    _determine_processing_status,
)
from experiments.pipeline.process_statement_auto import (
    process_statement_auto,
)
from experiments.pipeline.route_statement_extraction import (
    ExtractionRoutingDecision,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)
from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


FALLBACK_EXTRACTION_METHOD = "multilingual_api_fallback"


@dataclass(frozen=True)
class StatementFallbackRoutingDecision:
    """
    Describe how Recon routed one statement through the deterministic
    pipeline and, when necessary, the multilingual API fallback.

    The deterministic routing decision is always preserved. Provider
    details are populated only when the external fallback is actually
    used.
    """

    deterministic_routing: ExtractionRoutingDecision
    fallback_decision: FallbackDecision
    fallback_enabled: bool
    fallback_used: bool

    provider: str | None = None
    provider_model: str | None = None

    detected_language: str | None = None
    detected_language_confidence: float | None = None
    provider_confidence: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "deterministic_routing": (
                self.deterministic_routing.as_dict()
            ),
            "fallback_decision": (
                self.fallback_decision.as_dict()
            ),
            "fallback_enabled": self.fallback_enabled,
            "fallback_used": self.fallback_used,
            "provider": self.provider,
            "provider_model": self.provider_model,
            "detected_language": self.detected_language,
            "detected_language_confidence": (
                self.detected_language_confidence
            ),
            "provider_confidence": self.provider_confidence,
        }


def _build_fallback_document(
    deterministic_result: FinalStatementResult,
) -> DocumentInformation:
    """
    Preserve the deterministic document identity while recording that
    the final transaction extraction came from the multilingual API
    fallback.
    """

    document = deterministic_result.document

    return DocumentInformation(
        document_id=document.document_id,
        statement_id=document.statement_id,
        account_id=document.account_id,
        source_path=document.source_path,
        page_count=document.page_count,
        extraction_method=FALLBACK_EXTRACTION_METHOD,
    )


def _fallback_metadata(
    *,
    metadata: dict[str, Any],
    provider: FallbackProvider,
    detected_language: str | None,
    detected_language_confidence: float | None,
    provider_confidence: float | None,
    provider_warnings: list[str],
) -> dict[str, Any]:
    """
    Add provider provenance without allowing the provider to decide
    reconciliation or final processing status.

    Provider warnings are retained separately from Recon's canonical
    reconciliation warnings. This prevents an informational provenance
    warning, such as page-level source geometry, from automatically
    changing a financially reconciled result to review_required.
    """

    enriched = dict(metadata)

    enriched["fallback_provider"] = provider.provider_name
    enriched["fallback_provider_model"] = provider.model_name
    enriched["fallback_detected_language"] = detected_language
    enriched["fallback_detected_language_confidence"] = (
        detected_language_confidence
    )
    enriched["fallback_provider_confidence"] = provider_confidence
    enriched["fallback_warnings"] = list(provider_warnings)

    return enriched


def process_statement_with_fallback(
    pdf_path: str | Path,
    *,
    currency: str | None = None,
    statement_year: int | None = None,
    tenant_id: str = "tenant_01",
    dpi: int = 300,
    language: str = "eng",
    date_order: str = "MDY",
    page_segmentation_mode: int = 6,
    minimum_ocr_confidence: float = 0.20,
    pipeline_version: str = "0.7.0",
    enable_fallback: bool = True,
    language_hint: str | None = None,
    fallback_provider: FallbackProvider | None = None,
) -> tuple[
    FinalStatementResult,
    StatementFallbackRoutingDecision,
]:
    """
    Process a statement deterministically first and use a multilingual
    extraction provider only when Recon's fallback policy says the
    deterministic result is inadequate.

    Accounting authority remains inside Recon:
        1. deterministic extraction runs first;
        2. fallback policy evaluates extraction quality;
        3. provider performs extraction only when required;
        4. provider rows are normalized by Recon;
        5. Recon performs consolidation and reconciliation;
        6. Recon determines the final processing status.

    This initial orchestrator intentionally handles the case where the
    deterministic pipeline returns a result that is low quality. Hard
    deterministic extraction exceptions remain handled by the existing
    safe wrapper until the exception-routing phase is added.
    """

    statement_path = Path(
        pdf_path
    ).expanduser().resolve()

    deterministic_result, deterministic_routing = (
        process_statement_auto(
            statement_path,
            currency=currency,
            statement_year=statement_year,
            tenant_id=tenant_id,
            dpi=dpi,
            language=language,
            date_order=date_order,
            page_segmentation_mode=page_segmentation_mode,
            minimum_ocr_confidence=minimum_ocr_confidence,
            pipeline_version=pipeline_version,
        )
    )

    fallback_decision = evaluate_fallback_need(
        deterministic_result
    )

    if (
        not enable_fallback
        or not fallback_decision.use_fallback
    ):
        routing = StatementFallbackRoutingDecision(
            deterministic_routing=deterministic_routing,
            fallback_decision=fallback_decision,
            fallback_enabled=enable_fallback,
            fallback_used=False,
        )

        return deterministic_result, routing

    provider: FallbackProvider

    if fallback_provider is None:
        # Lazy import:
        # google-genai is loaded only when the real Gemini fallback
        # is actually required. Mocked tests and successful
        # deterministic runs therefore do not import the SDK.
        from experiments.fallback.gemini_provider import (
            GeminiFallbackProvider,
        )

        provider = GeminiFallbackProvider()
    else:
        provider = fallback_provider

    request = FallbackExtractionRequest(
        statement_path=statement_path,
        currency=currency,
        statement_year=statement_year,
        date_order=date_order,
        language_hint=language_hint,
    )

    provider_result = provider.extract_statement(
        request
    )

    validate_provider_result(
        provider,
        provider_result,
    )

    metadata = _fallback_metadata(
        metadata=provider_result.metadata,
        provider=provider,
        detected_language=provider_result.detected_language,
        detected_language_confidence=(
            provider_result.detected_language_confidence
        ),
        provider_confidence=(
            provider_result.provider_confidence
        ),
        provider_warnings=provider_result.warnings,
    )

    reconciliation_result = reconcile_statement(
        provider_result.recon_transaction_records(),
        metadata,
        statement_year=statement_year,
        extraction_method=FALLBACK_EXTRACTION_METHOD,
        date_order=date_order,
    )

    normalized_transactions = reconciliation_result[
        "transactions"
    ]

    if not normalized_transactions:
        raise ValueError(
            "Multilingual API fallback produced no usable "
            "transactions after Recon normalization."
        )

    warnings = _collect_warnings(
        metadata,
        reconciliation_result,
    )

    processing_status = _determine_processing_status(
        metadata,
        reconciliation_result,
        warnings,
    )

    result = FinalStatementResult(
        document=_build_fallback_document(
            deterministic_result
        ),
        metadata=metadata,
        transactions=normalized_transactions,
        consolidation=reconciliation_result[
            "consolidation"
        ],
        reconciliation=reconciliation_result[
            "reconciliation"
        ],
        processing_status=processing_status,
        warnings=warnings,
        pipeline_version=pipeline_version,
    )

    routing = StatementFallbackRoutingDecision(
        deterministic_routing=deterministic_routing,
        fallback_decision=fallback_decision,
        fallback_enabled=True,
        fallback_used=True,
        provider=provider_result.provider,
        provider_model=provider_result.provider_model,
        detected_language=(
            provider_result.detected_language
        ),
        detected_language_confidence=(
            provider_result.detected_language_confidence
        ),
        provider_confidence=(
            provider_result.provider_confidence
        ),
    )

    return result, routing