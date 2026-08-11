"""Tests for SQLite database persistence and repositories."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.db.database import Base
from backend.app.db.repository import (
    create_statement_record,
    get_statement_record,
    load_statement_result,
    update_statement_processing_result,
)


@pytest.fixture
def database() -> Session:
    """Create a temporary in-memory SQLite session."""

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        yield session


def test_statement_record_can_be_saved(
    database: Session,
) -> None:
    record = create_statement_record(
        database,
        statement_id="statement-123",
        original_filename="statement.pdf",
        stored_filename="statement-123.pdf",
        content_type="application/pdf",
        file_size_bytes=2048,
        sha256="a" * 64,
        uploaded_at=datetime.now(UTC),
    )

    assert record.statement_id == "statement-123"
    assert record.original_filename == "statement.pdf"
    assert record.status == "uploaded"
    assert record.file_size_bytes == 2048


def test_statement_record_can_be_retrieved(
    database: Session,
) -> None:
    create_statement_record(
        database,
        statement_id="statement-456",
        original_filename="bank.pdf",
        stored_filename="statement-456.pdf",
        content_type="application/pdf",
        file_size_bytes=4096,
        sha256="b" * 64,
        uploaded_at=datetime.now(UTC),
    )

    saved_record = get_statement_record(
        database,
        "statement-456",
    )

    assert saved_record is not None
    assert saved_record.original_filename == "bank.pdf"


def test_duplicate_statement_record_is_rejected(
    database: Session,
) -> None:
    values = {
        "statement_id": "statement-duplicate",
        "original_filename": "bank.pdf",
        "stored_filename": "statement-duplicate.pdf",
        "content_type": "application/pdf",
        "file_size_bytes": 1024,
        "sha256": "c" * 64,
        "uploaded_at": datetime.now(UTC),
    }

    create_statement_record(
        database,
        **values,
    )

    with pytest.raises(
        ValueError,
        match="already exists",
    ):
        create_statement_record(
            database,
            **values,
        )


def test_statement_processing_result_can_be_saved(
    database: Session,
) -> None:
    statement_id = "statement-result"

    create_statement_record(
        database,
        statement_id=statement_id,
        original_filename="result.pdf",
        stored_filename=f"{statement_id}.pdf",
        content_type="application/pdf",
        file_size_bytes=8192,
        sha256="d" * 64,
        uploaded_at=datetime.now(UTC),
    )

    processing_result = {
        "statement_id": statement_id,
        "processing_status": "review_required",
        "succeeded": True,
        "error": None,
        "result": {
            "extraction_route": "ocr",
            "transaction_count": 21,
            "warnings": [
                "Manual review required."
            ],
            "reconciliation": {
                "status": "reconciled",
                "difference": "0.00",
            },
        },
    }

    updated_record = update_statement_processing_result(
        database,
        statement_id=statement_id,
        processing_status="review_required",
        result=processing_result,
    )

    assert updated_record.status == "review_required"
    assert updated_record.processing_status == "review_required"
    assert updated_record.extraction_route == "ocr"
    assert updated_record.transaction_count == 21
    assert updated_record.reconciliation_status == "reconciled"

    loaded_result = load_statement_result(updated_record)

    assert loaded_result == processing_result


def test_missing_statement_update_is_rejected(
    database: Session,
) -> None:
    with pytest.raises(
        LookupError,
        match="Statement record not found",
    ):
        update_statement_processing_result(
            database,
            statement_id="missing-statement",
            processing_status="failed",
            result={
                "processing_status": "failed",
            },
        )