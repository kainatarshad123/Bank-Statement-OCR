"""Tests for uploaded statement processing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import statements as statements_routes
from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.services import statement_processing

client = TestClient(app)


@dataclass
class FakeProcessingOutcome:
    """Minimal pipeline outcome used by backend tests."""

    processing_status: str
    succeeded: bool
    result: Any
    extraction_routing: Any
    error: Any
    warnings: list[str]


@pytest.fixture
def processing_settings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Settings:
    """Use isolated statement storage during processing tests."""

    settings = Settings(
        upload_directory=tmp_path / "uploads",
        generated_directory=tmp_path / "generated",
    )
    settings.ensure_storage_directories()

    monkeypatch.setattr(
        statements_routes,
        "get_settings",
        lambda: settings,
    )

    return settings


def create_uploaded_pdf(
    settings: Settings,
    statement_id: str,
) -> Path:
    """Create a placeholder stored PDF for service lookup."""

    stored_path = settings.upload_directory / f"{statement_id}.pdf"
    stored_path.write_bytes(b"%PDF-1.4\n% test placeholder\n")
    return stored_path


def test_missing_statement_returns_404(
    processing_settings: Settings,
) -> None:
    """A missing uploaded statement should return a safe 404 error."""

    response = client.post(
        "/api/statements/missing-id/process",
        json={},
    )

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "statement_not_found",
            "message": (
                "The requested uploaded statement was not found."
            ),
            "details": {
                "statement_id": "missing-id",
            },
        }
    }


def test_successful_processing_response(
    processing_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful pipeline result should be returned safely."""

    statement_id = "statement-123"
    create_uploaded_pdf(processing_settings, statement_id)

    fake_outcome = FakeProcessingOutcome(
        processing_status="completed",
        succeeded=True,
        result={
            "document": {
                "document_id": "doc-123",
                "source_path": (
                    r"D:\Bank-Statement-OCR\private_data\statement.pdf"
                ),
            },
            "transactions": [
                {
                    "sequence": 1,
                    "amount": "10.00",
                }
            ],
        },
        extraction_routing={
            "selected_route": "native_text",
            "source_path": (
                r"D:\Bank-Statement-OCR\private_data\statement.pdf"
            ),
        },
        error=None,
        warnings=[],
    )

    monkeypatch.setattr(
        statement_processing,
        "process_statement_safely",
        lambda *args, **kwargs: fake_outcome,
    )

    response = client.post(
        f"/api/statements/{statement_id}/process",
        json={
            "currency": "GBP",
            "statement_year": 2026,
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["statement_id"] == statement_id
    assert result["processing_status"] == "completed"
    assert result["succeeded"] is True
    assert result["error"] is None
    assert result["warnings"] == []

    assert "source_path" not in result["result"]["document"]
    assert "source_path" not in result["extraction_routing"]


def test_review_required_processing_response(
    processing_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A reconciled statement may still require manual review."""

    statement_id = "statement-review"
    create_uploaded_pdf(processing_settings, statement_id)

    fake_outcome = FakeProcessingOutcome(
        processing_status="review_required",
        succeeded=True,
        result={
            "processing_status": "review_required",
            "reconciliation": {
                "status": "reconciled",
                "calculated_closing_balance": "586.71",
                "balance_difference": "0.00",
            },
        },
        extraction_routing={
            "selected_route": "ocr",
        },
        error=None,
        warnings=[
            "bank_name_missing",
            "unmatched_detail_rows",
        ],
    )

    monkeypatch.setattr(
        statement_processing,
        "process_statement_safely",
        lambda *args, **kwargs: fake_outcome,
    )

    response = client.post(
        f"/api/statements/{statement_id}/process",
        json={},
    )

    assert response.status_code == 200

    result = response.json()

    assert result["processing_status"] == "review_required"
    assert result["succeeded"] is True
    assert result["result"]["reconciliation"]["status"] == "reconciled"
    assert result["warnings"] == [
        "bank_name_missing",
        "unmatched_detail_rows",
    ]


def test_safe_pipeline_failure_response(
    processing_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A controlled pipeline failure should not expose internal paths."""

    statement_id = "statement-failed"
    create_uploaded_pdf(processing_settings, statement_id)

    fake_error = SimpleNamespace(
        code="invalid_pdf",
        message="The uploaded statement could not be processed.",
        exception_type="FileDataError",
        retryable=False,
        traceback=r"D:\private\traceback.txt",
    )

    fake_outcome = FakeProcessingOutcome(
        processing_status="failed",
        succeeded=False,
        result=None,
        extraction_routing=None,
        error=fake_error,
        warnings=[],
    )

    monkeypatch.setattr(
        statement_processing,
        "process_statement_safely",
        lambda *args, **kwargs: fake_outcome,
    )

    response = client.post(
        f"/api/statements/{statement_id}/process",
        json={},
    )

    assert response.status_code == 200

    result = response.json()

    assert result["processing_status"] == "failed"
    assert result["succeeded"] is False
    assert result["result"] is None
    assert result["error"] == {
        "code": "invalid_pdf",
        "message": "The uploaded statement could not be processed.",
        "exception_type": "FileDataError",
        "retryable": False,
    }

    assert "traceback" not in str(result)