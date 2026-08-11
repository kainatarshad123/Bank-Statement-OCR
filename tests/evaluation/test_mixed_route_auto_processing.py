from __future__ import annotations

import importlib
from pathlib import Path

import pytest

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
        pipeline_version="0.5.0",
    )


def create_pdf(
    tmp_path: Path,
    filename: str,
) -> Path:
    path = tmp_path / filename
    path.write_bytes(
        b"%PDF-1.4\n"
    )
    return path


def test_native_route_calls_native_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "native.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="native_text",
        reason="sufficient_embedded_text_available",
        page_count=1,
        native_text_pages=1,
        ocr_candidate_pages=0,
        document_word_count=100,
    )

    expected = build_result(
        "native_text"
    )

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


def test_ocr_route_calls_scanned_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "scanned.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="ocr",
        reason="insufficient_native_text",
        page_count=2,
        native_text_pages=0,
        ocr_candidate_pages=2,
        document_word_count=0,
    )

    expected = build_result(
        "ocr"
    )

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


def test_mixed_route_calls_mixed_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "mixed.pdf",
    )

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

    expected = build_result(
        "mixed"
    )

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

    result, returned_decision = (
        process_statement_auto(pdf)
    )

    assert result is expected
    assert result.document.extraction_method == "mixed"
    assert returned_decision.route == "mixed"


def test_mixed_route_does_not_call_full_ocr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "mixed-no-full-ocr.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="mixed",
        reason="mixed_pages",
        page_count=3,
        native_text_pages=2,
        ocr_candidate_pages=1,
        document_word_count=200,
    )

    expected = build_result(
        "mixed"
    )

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
            "Full OCR pipeline should not be called."
        )

    monkeypatch.setattr(
        auto_module,
        "process_scanned_statement",
        fail_full_ocr,
    )

    result, _ = process_statement_auto(
        pdf
    )

    assert result is expected


def test_mixed_route_passes_processing_options(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "mixed-options.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="mixed",
        reason="mixed_pages",
        page_count=2,
        native_text_pages=1,
        ocr_candidate_pages=1,
        document_word_count=150,
    )

    expected = build_result(
        "mixed"
    )

    captured: dict = {}

    monkeypatch.setattr(
        auto_module,
        "route_statement_extraction",
        lambda path: decision,
    )

    def fake_mixed_pipeline(
        path: Path,
        **kwargs,
    ) -> FinalStatementResult:
        captured.update(kwargs)
        return expected

    monkeypatch.setattr(
        auto_module,
        "process_mixed_statement",
        fake_mixed_pipeline,
    )

    process_statement_auto(
        pdf,
        currency="USD",
        statement_year=2025,
        dpi=250,
        language="eng",
        page_segmentation_mode=4,
        minimum_ocr_confidence=0.35,
        pipeline_version="9.9.9",
    )

    assert captured["currency"] == "USD"
    assert captured["statement_year"] == 2025
    assert captured["dpi"] == 250
    assert captured["language"] == "eng"
    assert captured[
        "page_segmentation_mode"
    ] == 4
    assert captured[
        "minimum_ocr_confidence"
    ] == 0.35
    assert captured[
        "pipeline_version"
    ] == "9.9.9"


def test_ocr_route_does_not_call_mixed_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "ocr-only.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="ocr",
        reason="scanned_document",
        page_count=1,
        native_text_pages=0,
        ocr_candidate_pages=1,
        document_word_count=0,
    )

    expected = build_result(
        "ocr"
    )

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

    def fail_mixed(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Mixed pipeline should not be called."
        )

    monkeypatch.setattr(
        auto_module,
        "process_mixed_statement",
        fail_mixed,
    )

    result, _ = process_statement_auto(
        pdf
    )

    assert result is expected


def test_native_route_does_not_call_other_pipelines(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "native-only.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="native_text",
        reason="embedded_text",
        page_count=1,
        native_text_pages=1,
        ocr_candidate_pages=0,
        document_word_count=100,
    )

    expected = build_result(
        "native_text"
    )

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

    def fail_pipeline(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Incorrect extraction pipeline called."
        )

    monkeypatch.setattr(
        auto_module,
        "process_scanned_statement",
        fail_pipeline,
    )

    monkeypatch.setattr(
        auto_module,
        "process_mixed_statement",
        fail_pipeline,
    )

    result, _ = process_statement_auto(
        pdf
    )

    assert result is expected


def test_default_pipeline_version_is_phase_8_5(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf = create_pdf(
        tmp_path,
        "version.pdf",
    )

    decision = ExtractionRoutingDecision(
        route="mixed",
        reason="mixed_pages",
        page_count=2,
        native_text_pages=1,
        ocr_candidate_pages=1,
        document_word_count=100,
    )

    expected = build_result(
        "mixed"
    )

    captured: dict = {}

    monkeypatch.setattr(
        auto_module,
        "route_statement_extraction",
        lambda path: decision,
    )

    def fake_mixed(
        path: Path,
        **kwargs,
    ) -> FinalStatementResult:
        captured.update(kwargs)
        return expected

    monkeypatch.setattr(
        auto_module,
        "process_mixed_statement",
        fake_mixed,
    )

    process_statement_auto(pdf)

    assert captured[
        "pipeline_version"
    ] == "0.5.0"
