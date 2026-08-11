from __future__ import annotations

from pathlib import Path
from typing import Any

from experiments.fallback.schema import (
    FallbackExtractionResult,
    FallbackTransactionRow,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)
import experiments.pipeline.process_statement_with_fallback as fallback_pipeline


class FakeRouting:
    def __init__(self, route: str = "native_text") -> None:
        self.route = route

    def as_dict(self) -> dict[str, Any]:
        return {
            "route": self.route,
            "reason": "test_route",
            "page_count": 1,
            "native_text_pages": 1,
            "ocr_candidate_pages": 0,
            "document_word_count": 100,
        }


class FailingProvider:
    provider_name = "should_not_run"
    model_name = "should_not_run"

    def extract_statement(self, request: Any) -> FallbackExtractionResult:
        raise AssertionError(
            "Fallback provider must not run for a usable "
            "deterministic result."
        )


class FakeFallbackProvider:
    provider_name = "fake_multilingual_provider"
    model_name = "fake-model-1"

    def __init__(self) -> None:
        self.call_count = 0
        self.last_request: Any = None

    def extract_statement(
        self,
        request: Any,
    ) -> FallbackExtractionResult:
        self.call_count += 1
        self.last_request = request

        page_box = {
            "x0": 0.0,
            "y0": 0.0,
            "x1": 595.0,
            "y1": 842.0,
            "page_width": 595.0,
            "page_height": 842.0,
            "coordinate_origin": "top_left",
        }

        return FallbackExtractionResult(
            provider=self.provider_name,
            provider_model=self.model_name,
            detected_language="ar",
            detected_language_confidence=0.99,
            provider_confidence=0.98,
            metadata={
                "currency": {
                    "value": "SAR",
                    "confidence": 0.98,
                    "source": "multilingual_api_fallback",
                    "raw_value": "SAR",
                    "needs_review": False,
                },
                "opening_balance": {
                    "value": "1000.00",
                    "confidence": 0.98,
                    "source": "multilingual_api_fallback",
                    "raw_value": "1,000.00",
                    "needs_review": False,
                },
                "closing_balance": {
                    "value": "1100.00",
                    "confidence": 0.98,
                    "source": "multilingual_api_fallback",
                    "raw_value": "1,100.00",
                    "needs_review": False,
                },
                "metadata_warnings": [],
                "balance_warnings": [],
            },
            transactions=[
                FallbackTransactionRow(
                    date="01/08/2026",
                    description="Salary deposit",
                    credit="200.00",
                    balance="1200.00",
                    currency="SAR",
                    page_number=1,
                    row_confidence=0.99,
                    source_bounding_box=page_box,
                    provider_row_id="fake-1",
                ),
                FallbackTransactionRow(
                    date="02/08/2026",
                    description="Utility payment",
                    debit="100.00",
                    balance="1100.00",
                    currency="SAR",
                    page_number=1,
                    row_confidence=0.99,
                    source_bounding_box=page_box,
                    provider_row_id="fake-2",
                ),
            ],
            warnings=[
                "fallback_source_geometry_page_level",
            ],
            raw_response_id="fake-response-1",
        )


def _document() -> DocumentInformation:
    return DocumentInformation(
        document_id="doc-test-1",
        statement_id="stmt-test-1",
        account_id="acct-test-1",
        source_path="statement.pdf",
        page_count=1,
        extraction_method="native_text",
    )


def _usable_deterministic_result() -> FinalStatementResult:
    return FinalStatementResult(
        document=_document(),
        metadata={
            "metadata_warnings": [],
            "balance_warnings": [],
        },
        transactions=[
            {
                "transaction_index": 1,
                "description": "Existing deterministic transaction",
            }
        ],
        consolidation={},
        reconciliation={
            "status": "reconciled",
            "checked_balance_count": 1,
            "matched_balance_count": 1,
            "mismatched_balance_count": 0,
        },
        processing_status="completed",
        warnings=[],
        pipeline_version="0.7.0",
    )


def _bad_deterministic_result() -> FinalStatementResult:
    return FinalStatementResult(
        document=_document(),
        metadata={
            "metadata_warnings": [],
            "balance_warnings": [],
        },
        transactions=[],
        consolidation={},
        reconciliation={
            "status": "not_reconciled",
            "checked_balance_count": 0,
            "matched_balance_count": 0,
            "mismatched_balance_count": 0,
        },
        processing_status="review_required",
        warnings=[],
        pipeline_version="0.7.0",
    )


def test_usable_deterministic_result_does_not_call_fallback(
    monkeypatch,
) -> None:
    deterministic_result = _usable_deterministic_result()
    deterministic_routing = FakeRouting()

    def fake_process_statement_auto(*args, **kwargs):
        return deterministic_result, deterministic_routing

    monkeypatch.setattr(
        fallback_pipeline,
        "process_statement_auto",
        fake_process_statement_auto,
    )

    result, routing = (
        fallback_pipeline.process_statement_with_fallback(
            Path("statement.pdf"),
            statement_year=2026,
            date_order="DMY",
            fallback_provider=FailingProvider(),
        )
    )

    assert result is deterministic_result
    assert routing.fallback_decision.use_fallback is False
    assert routing.fallback_used is False
    assert routing.provider is None
    assert routing.provider_model is None


def test_bad_deterministic_result_uses_fallback_and_reconciles(
    monkeypatch,
) -> None:
    deterministic_result = _bad_deterministic_result()
    deterministic_routing = FakeRouting()
    provider = FakeFallbackProvider()

    def fake_process_statement_auto(*args, **kwargs):
        return deterministic_result, deterministic_routing

    monkeypatch.setattr(
        fallback_pipeline,
        "process_statement_auto",
        fake_process_statement_auto,
    )

    result, routing = (
        fallback_pipeline.process_statement_with_fallback(
            Path("statement.pdf"),
            statement_year=2026,
            date_order="DMY",
            fallback_provider=provider,
        )
    )

    assert provider.call_count == 1
    assert provider.last_request is not None

    assert routing.fallback_decision.use_fallback is True
    assert routing.fallback_used is True
    assert routing.provider == provider.provider_name
    assert routing.provider_model == provider.model_name
    assert routing.detected_language == "ar"

    assert result.document.extraction_method == (
        "multilingual_api_fallback"
    )
    assert len(result.transactions) == 2

    reconciliation = result.reconciliation

    assert reconciliation["status"] == "reconciled"
    assert reconciliation["opening_balance"] == "1000.00"
    assert reconciliation["closing_balance"] == "1100.00"
    assert reconciliation["calculated_closing_balance"] == "1100.00"
    assert reconciliation["balance_difference"] == "0.00"
    assert reconciliation["checked_balance_count"] == 2
    assert reconciliation["matched_balance_count"] == 2
    assert reconciliation["mismatched_balance_count"] == 0

    assert result.processing_status == "completed"

    assert result.metadata["fallback_provider"] == (
        provider.provider_name
    )
    assert result.metadata["fallback_provider_model"] == (
        provider.model_name
    )
    assert result.metadata["fallback_detected_language"] == "ar"

    # Informational provider provenance warnings are preserved without
    # turning an otherwise reconciled statement into review_required.
    assert result.metadata["fallback_warnings"] == [
        "fallback_source_geometry_page_level"
    ]
    assert result.warnings == []