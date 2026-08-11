"""Tests for secure bank-statement PDF uploads."""

from __future__ import annotations

import hashlib
from pathlib import Path

import fitz
import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import statements as statements_routes
from backend.app.core.config import Settings
from backend.app.main import app

client = TestClient(app)


def build_test_pdf() -> bytes:
    """Create a small valid in-memory PDF for upload tests."""

    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Bank Statement OCR API upload test",
    )

    pdf_bytes = document.tobytes()
    document.close()

    return pdf_bytes


@pytest.fixture
def upload_settings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Settings:
    """Use isolated temporary storage for each upload test."""

    settings = Settings(
        upload_directory=tmp_path / "uploads",
        generated_directory=tmp_path / "generated",
        max_upload_size_bytes=1024 * 1024,
    )

    monkeypatch.setattr(
        statements_routes,
        "get_settings",
        lambda: settings,
    )

    return settings


def test_valid_pdf_upload(
    upload_settings: Settings,
) -> None:
    """A valid PDF should be stored with a generated safe filename."""

    pdf_bytes = build_test_pdf()

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.pdf",
                pdf_bytes,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    result = response.json()

    assert result["original_filename"] == "statement.pdf"
    assert result["content_type"] == "application/pdf"
    assert result["file_size_bytes"] == len(pdf_bytes)
    assert result["sha256"] == hashlib.sha256(pdf_bytes).hexdigest()
    assert result["status"] == "uploaded"
    assert result["stored_filename"].endswith(".pdf")
    assert result["stored_filename"] != "statement.pdf"

    stored_path = (
        upload_settings.upload_directory
        / result["stored_filename"]
    )

    assert stored_path.exists()
    assert stored_path.read_bytes() == pdf_bytes


def test_rejects_invalid_extension(
    upload_settings: Settings,
) -> None:
    """Files without a PDF extension should be rejected."""

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.txt",
                build_test_pdf(),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_file_extension"


def test_rejects_invalid_mime_type(
    upload_settings: Settings,
) -> None:
    """Files with an unsupported MIME type should be rejected."""

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.pdf",
                build_test_pdf(),
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_mime_type"


def test_rejects_empty_pdf(
    upload_settings: Settings,
) -> None:
    """Empty uploads should be rejected safely."""

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.pdf",
                b"",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "empty_file"


def test_rejects_invalid_pdf_signature(
    upload_settings: Settings,
) -> None:
    """A fake PDF should be rejected before storage."""

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.pdf",
                b"This is not a PDF document.",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_pdf_signature"


def test_rejects_oversized_pdf(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Files exceeding the configured size limit should be rejected."""

    settings = Settings(
        upload_directory=tmp_path / "uploads",
        generated_directory=tmp_path / "generated",
        max_upload_size_bytes=20,
    )

    monkeypatch.setattr(
        statements_routes,
        "get_settings",
        lambda: settings,
    )

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.pdf",
                build_test_pdf(),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400

    error = response.json()["error"]

    assert error["code"] == "file_too_large"
    assert error["details"]["maximum_size_bytes"] == 20
    assert error["details"]["actual_size_bytes"] > 20