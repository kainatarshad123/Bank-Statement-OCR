from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from experiments.pipeline.process_statement_auto import (
    process_statement_auto,
)
from experiments.pipeline.route_statement_extraction import (
    ExtractionRoutingDecision,
    determine_extraction_route,
    route_statement_extraction,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)


router_module = importlib.import_module(
    "experiments.pipeline.route_statement_extraction"
)
auto_module = importlib.import_module(
    "experiments.pipeline.process_statement_auto"
)


def build_result(
    extraction_method: str,
) -> FinalStatementResult:
    return FinalStatementResult(
        document=DocumentInformation(
            document_id="doc_001",
            statement_id="stmt_001",
            account_id="acct_001",
            source_path="statement.pdf",
            page_count=2,
            extraction_method=extraction_method,
        ),
        metadata={
            "review_status": "approved",
        },
        transactions=[],
        consolidation={},
        reconciliation={
            "status": "reconciled",
        },
        processing_status="completed",
        pipeline_version="0.3.0",
    )


def test_native_route_selection() -> None:
    decision = determine_extraction_route(
        {
            "pages": [{}, {}],
            "native_text_available": True,
            "native_text_pages": 2,
            "ocr_candidate_pages": 0,
            "ocr_required": False,
            "document_word_count": 500,
        }
    )

    assert decision.route == "native_text"
    assert (
        decision.reason
        == "sufficient_embedded_text_available"
    )


def test_ocr_route_selection() -> None:
    decision = determine_extraction_route(
        {
            "pages": [{}, {}],
            "native_text_available": False,
            "native_text_pages": 0,
            "ocr_candidate_pages": 2,
            "ocr_required": True,
            "ocr_reason": "insufficient_native_text",
            "document_word_count": 4,
        }
    )

    assert decision.route == "ocr"
    assert decision.reason == "insufficient_native_text"


def test_mixed_route_selection() -> None:
    decision = determine_extraction_route(
        {
            "pages": [{}, {}, {}],
            "native_text_available": True,
            "native_text_pages": 2,
            "ocr_candidate_pages": 1,
            "ocr_required": True,
            "document_word_count": 350,
        }
    )

    assert decision.route == "mixed"
    assert decision.native_text_pages == 2
    assert decision.ocr_candidate_pages == 1


def test_routing_decision_serialization() -> None:
    decision = ExtractionRoutingDecision(
        route="ocr",
        reason="scanned_document",
        page_count=2,
        native_text_pages=0,
        ocr_candidate_pages=2,
        document_word_count=0,
    )

    assert decision.as_dict() == {
        "route": "ocr",
        "reason": "scanned_document",
        "page_count": 2,
        "native_text_pages": 0,
        "ocr_candidate_pages": 2,
        "document_word_count": 0,
    }


def test_invalid_inspection_type() -> None:
    with pytest.raises(
        TypeError,
        match="inspection must be a dictionary",
    ):
        determine_extraction_route([])


def test_missing_pdf_is_rejected(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        FileNotFoundError,
        match="Statement PDF not found",
    ):
        route_statement_extraction(
            tmp_path / "missing.pdf"
        )


def test_router_calls_pdf_inspection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = tmp_path / "statement.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")

    monkeypatch.setattr(
        router_module,
        "inspect_pdf",
        lambda path: {
            "pages": [{}],
            "native_text_available": True,
            "native_text_pages": 1,
            "ocr_candidate_pages": 0,
            "ocr_required": False,
            "document_word_count": 100,
        },
    )

    decision = route_statement_extraction(pdf)

    assert decision.route == "native_text"


def test_auto_pipeline_uses_native_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = tmp_path / "native.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")

    decision = ExtractionRoutingDecision(
        route="native_text",
        reason="sufficient_embedded_text_available",
        page_count=1,
        native_text_pages=1,
        ocr_candidate_pages=0,
        document_word_count=100,
    )
    expected = build_result("native_text")

    monkeypatch.setattr(
        auto_module,
        "route_statement_extraction",
        lambda path: decision,
    )
    monkeypatch.setattr(
        auto_module,
        "_process_native_statement",
        lambda *args, **kwargs: expected,
    )

    result, returned_decision = (
        process_statement_auto(pdf)
    )

    assert result is expected
    assert returned_decision.route == "native_text"


def test_auto_pipeline_uses_ocr_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = tmp_path / "scanned.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")

    decision = ExtractionRoutingDecision(
        route="ocr",
        reason="scanned_document",
        page_count=1,
        native_text_pages=0,
        ocr_candidate_pages=1,
        document_word_count=0,
    )
    expected = build_result("ocr")

    monkeypatch.setattr(
        auto_module,
        "route_statement_extraction",
        lambda path: decision,
    )
    monkeypatch.setattr(
        auto_module,
        "process_scanned_statement",
        lambda *args, **kwargs: expected,
    )

    result, returned_decision = (
        process_statement_auto(pdf)
    )

    assert result is expected
    assert returned_decision.route == "ocr"


def test_mixed_route_uses_mixed_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = tmp_path / "mixed.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")

    decision = ExtractionRoutingDecision(
        route="mixed",
        reason=(
            "document_contains_native_and_ocr_candidate_pages"
        ),
        page_count=2,
        native_text_pages=1,
        ocr_candidate_pages=1,
        document_word_count=120,
    )

    expected = build_result("mixed")

    monkeypatch.setattr(
        auto_module,
        "route_statement_extraction",
        lambda path: decision,
    )

    monkeypatch.setattr(
        auto_module,
        "process_mixed_statement",
        lambda *args, **kwargs: expected,
    )

    def fail_full_ocr(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Full OCR pipeline should not be called "
            "for a mixed document."
        )

    monkeypatch.setattr(
        auto_module,
        "process_scanned_statement",
        fail_full_ocr,
    )

    result, returned_decision = (
        process_statement_auto(pdf)
    )

    assert result is expected
    assert (
        result.document.extraction_method
        == "mixed"
    )
    assert returned_decision.route == "mixed"
