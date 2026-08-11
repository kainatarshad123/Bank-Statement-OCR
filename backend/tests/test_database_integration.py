"""API and SQLite integration tests."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.api.routes import statements as statement_routes
from backend.app.db.database import Base
from backend.app.db.repository import (
    create_statement_record,
    get_statement_record,
)
from backend.app.main import app


client = TestClient(app)


@pytest.fixture
def database_session_factory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> sessionmaker[Session]:
    """Use a temporary SQLite database for API integration tests."""

    database_path = tmp_path / "integration.db"

    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=engine)

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    monkeypatch.setattr(
        statement_routes,
        "SessionLocal",
        factory,
    )

    return factory


def test_upload_creates_database_record(
    database_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful upload should create a SQLite record."""

    stored_file = SimpleNamespace(
        statement_id="statement-uploaded",
        original_filename="statement.pdf",
        stored_filename="statement-uploaded.pdf",
        content_type="application/pdf",
        file_size_bytes=2048,
        sha256="a" * 64,
        uploaded_at=datetime.now(UTC),
    )

    async def fake_validate_and_store_pdf(
        file: Any,
        settings: Any,
    ) -> SimpleNamespace:
        return stored_file

    monkeypatch.setattr(
        statement_routes,
        "validate_and_store_pdf",
        fake_validate_and_store_pdf,
    )

    monkeypatch.setattr(
        statement_routes,
        "save_statement_metadata",
        lambda statement_id, metadata: None,
    )

    response = client.post(
        "/api/statements/upload",
        files={
            "file": (
                "statement.pdf",
                b"%PDF-1.4 test",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    with database_session_factory() as database:
        record = get_statement_record(
            database,
            "statement-uploaded",
        )

    assert record is not None
    assert record.original_filename == "statement.pdf"
    assert record.status == "uploaded"


def test_processing_updates_database_record(
    database_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Processing should persist status and result data."""

    statement_id = "statement-processed"

    with database_session_factory() as database:
        create_statement_record(
            database,
            statement_id=statement_id,
            original_filename="statement.pdf",
            stored_filename=f"{statement_id}.pdf",
            content_type="application/pdf",
            file_size_bytes=4096,
            sha256="b" * 64,
            uploaded_at=datetime.now(UTC),
        )

    fake_response = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "extraction_route": "ocr",
            "transaction_count": 21,
            "warnings": [
                "Manual review required."
            ],
            "reconciliation": {
                "status": "reconciled",
            },
        },
        "extraction_routing": {
            "route": "ocr",
        },
        "error": None,
        "warnings": [
            "Manual review required."
        ],
    }

    monkeypatch.setattr(
        statement_routes,
        "process_uploaded_statement",
        lambda **kwargs: fake_response,
    )

    monkeypatch.setattr(
        statement_routes,
        "save_statement_result",
        lambda statement_id, result: None,
    )

    monkeypatch.setattr(
        statement_routes,
        "load_statement_metadata",
        lambda statement_id: None,
    )

    response = client.post(
        f"/api/statements/{statement_id}/process",
        json={},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == statement_id
    assert body["processing_status"] == "review_required"
    assert body["succeeded"] is True

    with database_session_factory() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

    assert record is not None
    assert record.status == "review_required"
    assert record.processing_status == "review_required"
    assert record.extraction_route == "ocr"
    assert record.transaction_count == 21
    assert record.reconciliation_status == "reconciled"


def test_metadata_endpoint_reads_from_database(
    database_session_factory: sessionmaker[Session],
) -> None:
    """Metadata retrieval should use the SQLite record."""

    with database_session_factory() as database:
        create_statement_record(
            database,
            statement_id="statement-metadata",
            original_filename="metadata.pdf",
            stored_filename="statement-metadata.pdf",
            content_type="application/pdf",
            file_size_bytes=1024,
            sha256="c" * 64,
            uploaded_at=datetime.now(UTC),
        )

    response = client.get(
        "/api/statements/statement-metadata"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["statement_id"] == "statement-metadata"
    assert body["original_filename"] == "metadata.pdf"
    assert body["status"] == "uploaded"
    assert body["has_result"] is False