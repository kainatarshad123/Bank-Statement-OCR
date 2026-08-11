from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

import experiments.pipeline.process_statement as pipeline_module

routing_module = importlib.import_module(
    "experiments.pipeline.route_statement_extraction"
)
from experiments.ocr.extract_scanned_pdf import (
    render_statement_image,
)
from experiments.pipeline.process_statement import (
    _collect_warnings,
    _determine_processing_status,
    _extract_parser_transactions,
    process_scanned_statement,
)
from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)
from experiments.pipeline.route_statement_extraction import (
    route_statement_extraction,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GENERATED_RESULTS_DIR = (
    PROJECT_ROOT
    / "development_artifacts"
    / "generated_results"
)

OCR_RESULT_PATH = (
    GENERATED_RESULTS_DIR
    / "ocr_pipeline_result.json"
)

METADATA_RESULT_PATH = (
    GENERATED_RESULTS_DIR
    / "statement_metadata_result.json"
)


@pytest.fixture(scope="module")
def source_payloads() -> tuple[dict[str, Any], dict[str, Any]]:
    ocr_payload = json.loads(
        OCR_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )
    metadata = json.loads(
        METADATA_RESULT_PATH.read_text(
            encoding="utf-8"
        )
    )
    return ocr_payload, metadata


@pytest.fixture
def fake_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "statement.pdf"
    path.write_bytes(b"%PDF-1.4\n")
    return path


@pytest.fixture
def fake_png(tmp_path: Path) -> Path:
    path = tmp_path / "statement.png"
    Image.new(
        "RGB",
        (120, 80),
        "white",
    ).save(path)
    return path


@pytest.fixture
def patched_pipeline(
    monkeypatch: pytest.MonkeyPatch,
    source_payloads: tuple[
        dict[str, Any],
        dict[str, Any],
    ],
) -> None:
    ocr_payload, metadata = source_payloads

    extraction = SimpleNamespace(
        document_id="doc_real_001",
        statement_id="stmt_real_001",
        account_id="acct_real_001",
        source_path="private_data/statement.pdf",
        page_count=2,
        lines=tuple(ocr_payload["lines"]),
        parser_result=ocr_payload["parser_result"],
    )

    monkeypatch.setattr(
        pipeline_module,
        "extract_scanned_pdf",
        lambda *args, **kwargs: extraction,
    )
    monkeypatch.setattr(
        pipeline_module,
        "extract_statement_image",
        lambda *args, **kwargs: extraction,
    )
    monkeypatch.setattr(
        pipeline_module,
        "extract_statement_metadata",
        lambda lines: metadata,
    )


def _write_test_image(
    path: Path,
) -> None:
    image = Image.new(
        "RGB",
        (120, 80),
        "white",
    )

    if path.suffix.lower() in {
        ".jpg",
        ".jpeg",
    }:
        image.save(
            path,
            format="JPEG",
        )
    elif path.suffix.lower() in {
        ".tif",
        ".tiff",
    }:
        image.save(
            path,
            format="TIFF",
        )
    else:
        image.save(
            path,
            format="PNG",
        )


def test_missing_pdf_is_rejected(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        FileNotFoundError,
        match="Statement PDF not found",
    ):
        process_scanned_statement(
            tmp_path / "missing.pdf"
        )


def test_non_pdf_input_is_rejected(
    tmp_path: Path,
) -> None:
    path = tmp_path / "statement.txt"
    path.write_text(
        "not a pdf",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="must be a PDF",
    ):
        process_scanned_statement(path)


def test_parser_transaction_mapping_support() -> None:
    result = _extract_parser_transactions(
        {
            "transactions": [
                {"sequence": 1},
                {"sequence": 2},
            ]
        }
    )

    assert result == [
        {"sequence": 1},
        {"sequence": 2},
    ]


def test_parser_result_requires_transactions() -> None:
    with pytest.raises(
        ValueError,
        match="must contain a transactions list",
    ):
        _extract_parser_transactions({})


def test_warning_collection_deduplicates() -> None:
    warnings = _collect_warnings(
        {
            "metadata_warnings": [
                "year_missing",
            ],
            "balance_warnings": [],
        },
        {
            "warnings": [
                "year_missing",
                "unmatched_detail",
            ]
        },
    )

    assert warnings == [
        "year_missing",
        "unmatched_detail",
    ]


def test_processing_status_completed_without_warnings() -> None:
    status = _determine_processing_status(
        {"review_status": "approved"},
        {
            "reconciliation": {
                "status": "reconciled",
            }
        },
        [],
    )

    assert status == "completed"


def test_processing_status_requires_review_for_warning() -> None:
    status = _determine_processing_status(
        {"review_status": "approved"},
        {
            "reconciliation": {
                "status": "reconciled",
            }
        },
        ["unmatched_detail"],
    )

    assert status == "review_required"


def test_real_unified_pipeline_result(
    fake_pdf: Path,
    patched_pipeline: None,
) -> None:
    result = process_scanned_statement(
        fake_pdf,
        pipeline_version="0.2.0",
    )

    assert result.document.document_id == "doc_real_001"
    assert result.document.page_count == 2
    assert result.transaction_count == 21
    assert result.is_reconciled is True
    assert result.processing_status == "review_required"


def test_real_unified_pipeline_financial_values(
    fake_pdf: Path,
    patched_pipeline: None,
) -> None:
    result = process_scanned_statement(fake_pdf)
    reconciliation = result.reconciliation

    assert reconciliation[
        "opening_balance"
    ] == "69.96"
    assert reconciliation[
        "closing_balance"
    ] == "586.71"
    assert reconciliation[
        "calculated_closing_balance"
    ] == "586.71"
    assert reconciliation[
        "balance_difference"
    ] == "0.00"
    assert reconciliation[
        "matched_balance_count"
    ] == 21


def test_real_unified_pipeline_serialization(
    fake_pdf: Path,
    patched_pipeline: None,
) -> None:
    serialized = process_scanned_statement(
        fake_pdf
    ).as_dict()

    assert serialized["schema_version"] == "1.0.0"
    assert serialized["pipeline_version"] == "0.2.0"
    assert serialized["transaction_count"] == 21
    assert serialized["is_reconciled"] is True
    assert serialized["requires_review"] is True

    assert serialized["consolidation"][
        "original_transaction_count"
    ] == 33
    assert serialized["consolidation"][
        "ledger_transaction_count"
    ] == 21


@pytest.mark.parametrize(
    "suffix",
    [
        ".png",
        ".jpg",
        ".jpeg",
        ".tif",
        ".tiff",
    ],
)
def test_supported_statement_images_render(
    tmp_path: Path,
    suffix: str,
) -> None:
    path = tmp_path / f"statement{suffix}"
    _write_test_image(path)

    rendered_pages = render_statement_image(
        path,
        dpi=300,
    )

    assert len(rendered_pages) == 1
    assert rendered_pages[0].page_number == 1
    assert rendered_pages[0].image_width == 120
    assert rendered_pages[0].image_height == 80
    assert rendered_pages[0].scale_x == pytest.approx(
        300 / 72
    )
    assert rendered_pages[0].scale_y == pytest.approx(
        300 / 72
    )


@pytest.mark.parametrize(
    "suffix",
    [
        ".png",
        ".jpg",
        ".jpeg",
        ".tif",
        ".tiff",
    ],
)
def test_supported_statement_images_route_directly_to_ocr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    suffix: str,
) -> None:
    path = tmp_path / f"statement{suffix}"
    _write_test_image(path)

    def fail_if_pdf_inspection_runs(
        *args: Any,
        **kwargs: Any,
    ) -> None:
        raise AssertionError(
            "inspect_pdf must not run for image inputs."
        )

    monkeypatch.setattr(
        routing_module,
        "inspect_pdf",
        fail_if_pdf_inspection_runs,
    )

    decision = route_statement_extraction(path)

    assert decision.route == "ocr"
    assert decision.reason == "image_input_requires_ocr"
    assert decision.page_count == 1
    assert decision.native_text_pages == 0
    assert decision.ocr_candidate_pages == 1
    assert decision.document_word_count == 0


def test_multiframe_tiff_preserves_page_count(
    tmp_path: Path,
) -> None:
    path = tmp_path / "statement.tiff"

    first = Image.new(
        "RGB",
        (120, 80),
        "white",
    )
    second = Image.new(
        "RGB",
        (120, 80),
        "white",
    )

    first.save(
        path,
        format="TIFF",
        save_all=True,
        append_images=[second],
    )

    rendered_pages = render_statement_image(path)
    decision = route_statement_extraction(path)

    assert len(rendered_pages) == 2
    assert [
        page.page_number
        for page in rendered_pages
    ] == [1, 2]

    assert decision.route == "ocr"
    assert decision.page_count == 2
    assert decision.ocr_candidate_pages == 2


def test_image_input_uses_image_extractor(
    fake_png: Path,
    patched_pipeline: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_pdf_extractor(
        *args: Any,
        **kwargs: Any,
    ) -> None:
        raise AssertionError(
            "extract_scanned_pdf must not run for image inputs."
        )

    monkeypatch.setattr(
        pipeline_module,
        "extract_scanned_pdf",
        fail_pdf_extractor,
    )

    result = process_scanned_statement(
        fake_png,
        date_order="DMY",
    )

    assert result.document.extraction_method == "ocr"
    assert result.transaction_count == 21


def test_image_date_order_reaches_reconciliation(
    fake_png: Path,
    patched_pipeline: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    original_reconcile = pipeline_module.reconcile_statement

    def capture_date_order(
        *args: Any,
        **kwargs: Any,
    ) -> dict[str, Any]:
        captured["date_order"] = kwargs.get(
            "date_order"
        )
        return original_reconcile(
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        pipeline_module,
        "reconcile_statement",
        capture_date_order,
    )

    process_scanned_statement(
        fake_png,
        date_order="DMY",
    )

    assert captured["date_order"] == "DMY"


def test_missing_image_is_safely_classified(
    tmp_path: Path,
) -> None:
    outcome = process_statement_safely(
        tmp_path / "missing.png"
    )

    assert outcome.processing_status == "failed"
    assert outcome.succeeded is False
    assert outcome.error is not None
    assert outcome.error.code == "statement_not_found"
    assert outcome.error.retryable is False
    assert "image" in outcome.error.message.lower()


def test_corrupt_image_is_safely_classified(
    tmp_path: Path,
) -> None:
    path = tmp_path / "corrupt.png"
    path.write_bytes(
        b"this is not an image"
    )

    outcome = process_statement_safely(path)

    assert outcome.processing_status == "failed"
    assert outcome.succeeded is False
    assert outcome.error is not None
    assert outcome.error.code == "invalid_image"
    assert outcome.error.retryable is False


def test_unsupported_extension_is_safely_classified(
    tmp_path: Path,
) -> None:
    path = tmp_path / "statement.txt"
    path.write_text(
        "not a statement",
        encoding="utf-8",
    )

    outcome = process_statement_safely(path)

    assert outcome.processing_status == "failed"
    assert outcome.succeeded is False
    assert outcome.error is not None
    assert outcome.error.code == "invalid_file_type"
    assert outcome.error.retryable is False
