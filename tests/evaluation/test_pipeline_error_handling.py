from __future__ import annotations

import importlib

import pytest

from experiments.fallback.decision import (
    FallbackDecision,
)
from experiments.pipeline.process_statement_safely import (
    PipelineError,
    StatementProcessingOutcome,
    process_statement_safely,
)
from experiments.pipeline.process_statement_with_fallback import (
    StatementFallbackRoutingDecision,
)
from experiments.pipeline.route_statement_extraction import (
    ExtractionRoutingDecision,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)


safe_module = importlib.import_module(
    "experiments.pipeline.process_statement_safely"
)


def build_result(
    status: str = "completed",
) -> FinalStatementResult:
    return FinalStatementResult(
        document=DocumentInformation(
            document_id="doc_001",
            statement_id="stmt_001",
            account_id="acct_001",
            source_path="statement.pdf",
            page_count=2,
            extraction_method="ocr",
        ),
        metadata={
            "review_status": (
                "approved"
                if status == "completed"
                else "review_required"
            ),
        },
        transactions=[],
        consolidation={},
        reconciliation={
            "status": "reconciled",
        },
        processing_status=status,
        warnings=(
            []
            if status == "completed"
            else [
                "statement_period_year_missing"
            ]
        ),
        pipeline_version="0.7.0",
    )


def build_deterministic_routing(
) -> ExtractionRoutingDecision:
    return ExtractionRoutingDecision(
        route="ocr",
        reason="insufficient_native_text",
        page_count=2,
        native_text_pages=0,
        ocr_candidate_pages=2,
        document_word_count=0,
    )


def build_fallback_routing(
) -> StatementFallbackRoutingDecision:
    return StatementFallbackRoutingDecision(
        deterministic_routing=(
            build_deterministic_routing()
        ),
        fallback_decision=FallbackDecision(
            use_fallback=False,
            reason="deterministic_result_is_usable",
            signals=(),
        ),
        fallback_enabled=True,
        fallback_used=False,
    )


def test_successful_processing_outcome(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        lambda *args, **kwargs: (
            build_result("completed"),
            build_fallback_routing(),
        ),
    )

    outcome = process_statement_safely(
        "statement.pdf"
    )

    assert outcome.processing_status == "completed"
    assert outcome.succeeded is True
    assert outcome.error is None
    assert outcome.result is not None

    assert outcome.extraction_routing is not None
    assert outcome.extraction_routing["route"] == "ocr"
    assert outcome.extraction_routing[
        "fallback"
    ]["used"] is False


def test_review_required_outcome(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        lambda *args, **kwargs: (
            build_result(
                "review_required"
            ),
            build_fallback_routing(),
        ),
    )

    outcome = process_statement_safely(
        "statement.pdf"
    )

    assert (
        outcome.processing_status
        == "review_required"
    )
    assert outcome.succeeded is True
    assert outcome.warnings == [
        "statement_period_year_missing"
    ]

    assert outcome.extraction_routing is not None
    assert outcome.extraction_routing[
        "fallback"
    ]["used"] is False


def test_missing_statement_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise FileNotFoundError(
            "Statement PDF not found."
        )

    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        fail,
    )

    outcome = process_statement_safely(
        "missing.pdf"
    )

    assert outcome.processing_status == "failed"
    assert outcome.succeeded is False
    assert outcome.error is not None
    assert (
        outcome.error.code
        == "statement_not_found"
    )


def test_invalid_file_type_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise ValueError(
            "The statement input must be a PDF file."
        )

    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        fail,
    )

    outcome = process_statement_safely(
        "statement.txt"
    )

    assert outcome.error is not None
    assert (
        outcome.error.code
        == "invalid_file_type"
    )


def test_password_protected_pdf_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise RuntimeError(
            "PDF is encrypted and requires a password."
        )

    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        fail,
    )

    outcome = process_statement_safely(
        "protected.pdf"
    )

    assert outcome.error is not None
    assert (
        outcome.error.code
        == "password_protected_pdf"
    )


def test_invalid_pdf_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FileDataError(Exception):
        pass

    def fail(*args, **kwargs):
        raise FileDataError(
            "Failed to open file as type pdf."
        )

    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        fail,
    )

    outcome = process_statement_safely(
        "damaged.pdf"
    )

    assert outcome.error is not None
    assert outcome.error.code == "invalid_pdf"


def test_ocr_failure_is_retryable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise RuntimeError(
            "Tesseract OCR execution failed."
        )

    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        fail,
    )

    outcome = process_statement_safely(
        "statement.pdf"
    )

    assert outcome.error is not None
    assert (
        outcome.error.code
        == "extraction_failed"
    )
    assert outcome.error.retryable is True


def test_unknown_error_is_processing_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise RuntimeError(
            "Unexpected internal condition."
        )

    monkeypatch.setattr(
        safe_module,
        "process_statement_with_fallback",
        fail,
    )

    outcome = process_statement_safely(
        "statement.pdf"
    )

    assert outcome.error is not None
    assert (
        outcome.error.code
        == "processing_failed"
    )
    assert outcome.error.retryable is True


def test_failed_outcome_serialization() -> None:
    outcome = StatementProcessingOutcome(
        processing_status="failed",
        error=PipelineError(
            code="invalid_pdf",
            message="Invalid PDF.",
            exception_type="FileDataError",
            retryable=False,
        ),
        warnings=[
            "invalid_pdf"
        ],
    )

    serialized = outcome.as_dict()

    assert (
        serialized["processing_status"]
        == "failed"
    )
    assert serialized["succeeded"] is False
    assert serialized["result"] is None

    assert serialized["error"] is not None
    assert (
        serialized["error"]["code"]
        == "invalid_pdf"
    )


def test_failed_outcome_requires_error() -> None:
    with pytest.raises(
        ValueError,
        match="requires an error",
    ):
        StatementProcessingOutcome(
            processing_status="failed",
            error=None,
        )