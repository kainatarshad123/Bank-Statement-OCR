from __future__ import annotations

import pytest

from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)


def build_document() -> DocumentInformation:
    return DocumentInformation(
        document_id="doc_001",
        statement_id="stmt_001",
        account_id="acct_001",
        source_path="private_data/statements/test_statement.pdf",
        page_count=2,
        extraction_method="ocr",
    )


def build_result(
    *,
    status: str = "completed",
    warnings: list[str] | None = None,
) -> FinalStatementResult:
    return FinalStatementResult(
        document=build_document(),
        metadata={
            "currency": {
                "value": "USD",
            },
            "opening_balance": {
                "value": "69.96",
            },
            "closing_balance": {
                "value": "586.71",
            },
        },
        transactions=[
            {
                "transaction_index": 1,
                "description": "POS PURCHASE",
                "amount": "4.23",
            }
        ],
        consolidation={
            "original_transaction_count": 33,
            "ledger_transaction_count": 21,
        },
        reconciliation={
            "status": "reconciled",
            "calculated_closing_balance": "586.71",
            "balance_difference": "0.00",
        },
        processing_status=status,
        warnings=warnings or [],
    )


def test_document_information_serialization() -> None:
    document = build_document()

    assert document.as_dict() == {
        "document_id": "doc_001",
        "statement_id": "stmt_001",
        "account_id": "acct_001",
        "source_path": (
            "private_data/statements/"
            "test_statement.pdf"
        ),
        "page_count": 2,
        "extraction_method": "ocr",
    }


def test_document_page_count_must_be_positive() -> None:
    with pytest.raises(
        ValueError,
        match="page_count must be at least 1",
    ):
        DocumentInformation(
            document_id="doc_001",
            statement_id="stmt_001",
            account_id="acct_001",
            source_path="statement.pdf",
            page_count=0,
            extraction_method="ocr",
        )


def test_document_identifiers_cannot_be_empty() -> None:
    with pytest.raises(
        ValueError,
        match="document_id cannot be empty",
    ):
        DocumentInformation(
            document_id=" ",
            statement_id="stmt_001",
            account_id="acct_001",
            source_path="statement.pdf",
            page_count=1,
            extraction_method="ocr",
        )


def test_completed_result_properties() -> None:
    result = build_result()

    assert result.transaction_count == 1
    assert result.is_reconciled is True
    assert result.requires_review is False


def test_review_required_property() -> None:
    result = build_result(
        status="review_required",
        warnings=["statement_period_year_missing"],
    )

    assert result.requires_review is True
    assert result.processing_status == "review_required"


def test_failed_result_requires_warning() -> None:
    with pytest.raises(
        ValueError,
        match="must include at least one warning",
    ):
        build_result(
            status="failed",
            warnings=[],
        )


def test_invalid_processing_status_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="processing_status must be",
    ):
        build_result(
            status="unknown",
        )


def test_result_serialization() -> None:
    result = build_result()

    serialized = result.as_dict()

    assert serialized["schema_version"] == "1.0.0"
    assert serialized["pipeline_version"] == "0.1.0"
    assert serialized["transaction_count"] == 1
    assert serialized["processing_status"] == "completed"
    assert serialized["is_reconciled"] is True
    assert serialized["requires_review"] is False


def test_serialization_preserves_nested_sections() -> None:
    serialized = build_result().as_dict()

    assert serialized["metadata"]["currency"]["value"] == "USD"

    assert serialized["consolidation"][
        "ledger_transaction_count"
    ] == 21

    assert serialized["reconciliation"][
        "calculated_closing_balance"
    ] == "586.71"


def test_result_requires_correct_container_types() -> None:
    with pytest.raises(
        TypeError,
        match="transactions must be a list",
    ):
        FinalStatementResult(
            document=build_document(),
            metadata={},
            transactions={},
            consolidation={},
            reconciliation={},
            processing_status="completed",
        )
