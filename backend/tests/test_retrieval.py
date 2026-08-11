"""Tests for statement-result storage and retrieval endpoints."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import statements as statement_routes
from backend.app.main import app
from backend.app.services import result_storage


client = TestClient(app)


@pytest.fixture
def temporary_results_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Redirect result storage to a temporary directory."""

    monkeypatch.setattr(
        result_storage,
        "get_results_directory",
        lambda: tmp_path,
    )

    return tmp_path


def test_save_and_load_statement_result(
    temporary_results_directory: Path,
) -> None:
    statement_id = "test-statement-123"

    expected_result = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "transaction_count": 21,
        "reconciliation": {
            "status": "reconciled",
            "difference": "0.00",
        },
    }

    saved_path = result_storage.save_statement_result(
        statement_id,
        expected_result,
    )

    assert saved_path.exists()
    assert saved_path.parent == temporary_results_directory
    assert saved_path.name == f"{statement_id}.json"

    loaded_result = result_storage.load_statement_result(statement_id)

    assert loaded_result == expected_result


def test_load_missing_statement_result_returns_none(
    temporary_results_directory: Path,
) -> None:
    loaded_result = result_storage.load_statement_result(
        "missing-statement"
    )

    assert loaded_result is None


def test_statement_result_exists(
    temporary_results_directory: Path,
) -> None:
    statement_id = "existing-statement"

    assert result_storage.statement_result_exists(statement_id) is False

    result_storage.save_statement_result(
        statement_id,
        {
            "statement_id": statement_id,
            "processing_status": "completed",
        },
    )

    assert result_storage.statement_result_exists(statement_id) is True


def test_invalid_statement_identifier_is_rejected(
    temporary_results_directory: Path,
) -> None:
    with pytest.raises(
        ValueError,
        match="Invalid statement identifier",
    ):
        result_storage.get_result_path("../private-file")


def test_invalid_stored_json_raises_safe_error(
    temporary_results_directory: Path,
) -> None:
    statement_id = "damaged-result"
    result_path = temporary_results_directory / f"{statement_id}.json"
    result_path.write_text("{invalid-json", encoding="utf-8")

    with pytest.raises(
        RuntimeError,
        match="stored statement data could not be read",
    ):
        result_storage.load_statement_result(statement_id)


def test_get_statement_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statement_id = "statement-123"

    metadata: dict[str, Any] = {
        "statement_id": statement_id,
        "original_filename": "statement.pdf",
        "stored_filename": "statement-123.pdf",
        "content_type": "application/pdf",
        "file_size_bytes": 2048,
        "sha256": "a" * 64,
        "status": "uploaded",
        "uploaded_at": datetime.now(UTC).isoformat(),
    }

    monkeypatch.setattr(
        statement_routes,
        "load_statement_metadata",
        lambda requested_id: metadata.copy(),
    )
    monkeypatch.setattr(
        statement_routes,
        "statement_result_exists",
        lambda requested_id: False,
    )

    response = client.get(
        f"/api/statements/{statement_id}"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == statement_id
    assert body["original_filename"] == "statement.pdf"
    assert body["status"] == "uploaded"
    assert body["has_result"] is False


def test_get_missing_statement_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        statement_routes,
        "load_statement_metadata",
        lambda requested_id: None,
    )

    response = client.get(
        "/api/statements/missing-statement"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Statement not found."


def test_get_statement_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statement_id = "processed-statement"

    stored_result = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "error": None,
        "result": {
            "transaction_count": 21,
        },
    }

    monkeypatch.setattr(
        statement_routes,
        "load_statement_result",
        lambda requested_id: stored_result,
    )

    response = client.get(
        f"/api/statements/{statement_id}/result"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == statement_id
    assert body["processing_status"] == "review_required"
    assert body["result"] == stored_result


def test_get_missing_statement_result_returns_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        statement_routes,
        "load_statement_result",
        lambda requested_id: None,
    )

    response = client.get(
        "/api/statements/missing-statement/result"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Statement result not found."
    )