from __future__ import annotations

from copy import deepcopy

import pytest

from backend.app.schemas.corrections import (
    TransactionCorrectionRequest,
)
from backend.app.services.transaction_corrections import (
    apply_transaction_correction,
)


def _source(
    *,
    page_number: int = 1,
    source_text: str = "Test transaction",
) -> dict:
    return {
        "page_number": page_number,
        "bounding_box": {
            "x0": 10.0,
            "y0": 20.0,
            "x1": 200.0,
            "y1": 40.0,
            "page_width": 612.0,
            "page_height": 792.0,
            "coordinate_origin": "top-left",
        },
        "extraction_method": "native_text",
        "source_text": source_text,
        "confidence": 0.95,
    }


def _transaction(
    *,
    transaction_index: int,
    transaction_date: str,
    description: str,
    debit: str | None,
    credit: str | None,
    balance: str | None,
) -> dict:
    if debit is not None:
        transaction_type = "debit"
        amount = debit
    elif credit is not None:
        transaction_type = "credit"
        amount = credit
    else:
        transaction_type = "unknown"
        amount = None

    return {
        "transaction_index": transaction_index,
        "transaction_date": transaction_date,
        "description": description,
        "transaction_type": transaction_type,
        "amount": amount,
        "debit": debit,
        "credit": credit,
        "balance": balance,
        "currency": "USD",
        "source": _source(
            page_number=transaction_index,
            source_text=description,
        ),
        "raw_date": transaction_date,
        "raw_description": description,
        "raw_amount": amount,
        "confidence": 0.95,
        "status": "valid",
        "warnings": [],
    }


def _stored_response() -> dict:
    return {
        "statement_id": "statement-123",
        "processing_status": "review_required",
        "succeeded": True,
        "result": {
            "schema_version": "1.0.0",
            "pipeline_version": "0.1.0",
            "document": {
                "document_id": "document-123",
                "statement_id": "statement-123",
                "account_id": "account-123",
                "page_count": 2,
                "extraction_method": "native_text",
            },
            "metadata": {
                "currency": {
                    "value": "USD",
                },
                "opening_balance": {
                    "value": "1000.00",
                },
                "closing_balance": {
                    "value": "950.00",
                },
            },
            "transactions": [
                _transaction(
                    transaction_index=1,
                    transaction_date="2026-08-01",
                    description="Utility payment",
                    debit="150.00",
                    credit=None,
                    balance="900.00",
                ),
                _transaction(
                    transaction_index=2,
                    transaction_date="2026-08-02",
                    description="Refund",
                    debit=None,
                    credit="50.00",
                    balance="950.00",
                ),
            ],
            "consolidation": {},
            "reconciliation": {
                "status": "not_reconciled",
                "warnings": [
                    "statement_closing_balance_mismatch",
                ],
            },
            "transaction_count": 2,
            "processing_status": "review_required",
            "is_reconciled": False,
            "requires_review": True,
            "warnings": [
                "statement_closing_balance_mismatch",
            ],
        },
        "extraction_routing": {},
        "error": None,
        "warnings": [
            "statement_closing_balance_mismatch",
        ],
    }


def test_correct_debit_and_rerun_reconciliation() -> None:
    stored = _stored_response()

    correction = TransactionCorrectionRequest(
        debit="100.00",
        reason="OCR inserted an extra digit.",
    )

    (
        updated,
        corrected_transaction,
        corrected_fields,
    ) = apply_transaction_correction(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        correction=correction,
    )

    assert corrected_fields == ["debit"]

    assert corrected_transaction["debit"] == "100.00"
    assert corrected_transaction["credit"] is None
    assert corrected_transaction["amount"] == "100.00"
    assert corrected_transaction["transaction_type"] == "debit"

    result = updated["result"]

    assert result["reconciliation"]["status"] == "reconciled"
    assert result["is_reconciled"] is True
    assert result["requires_review"] is False
    assert result["processing_status"] == "completed"

    assert updated["processing_status"] == "completed"


def test_correction_preserves_original_source_evidence() -> None:
    stored = _stored_response()

    original_transaction = deepcopy(
        stored["result"]["transactions"][0]
    )

    correction = TransactionCorrectionRequest(
        description="Electricity bill",
    )

    (
        updated,
        corrected_transaction,
        _,
    ) = apply_transaction_correction(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        correction=correction,
    )

    assert corrected_transaction["description"] == "Electricity bill"

    assert (
        corrected_transaction["source"]
        == original_transaction["source"]
    )

    assert (
        corrected_transaction["raw_date"]
        == original_transaction["raw_date"]
    )

    assert (
        corrected_transaction["raw_description"]
        == original_transaction["raw_description"]
    )

    assert (
        corrected_transaction["raw_amount"]
        == original_transaction["raw_amount"]
    )

    history = updated["result"]["correction_history"]

    assert len(history) == 1

    assert history[0]["transaction_index"] == 1
    assert history[0]["corrected_fields"] == ["description"]

    assert (
        history[0]["changes"]["description"]["original_value"]
        == "Utility payment"
    )

    assert (
        history[0]["changes"]["description"]["corrected_value"]
        == "Electricity bill"
    )


def test_correction_can_change_debit_to_credit() -> None:
    stored = _stored_response()

    correction = TransactionCorrectionRequest(
        credit="100.00",
    )

    (
        _,
        corrected_transaction,
        corrected_fields,
    ) = apply_transaction_correction(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        correction=correction,
    )

    assert corrected_fields == ["credit"]

    assert corrected_transaction["debit"] is None
    assert corrected_transaction["credit"] == "100.00"
    assert corrected_transaction["amount"] == "100.00"
    assert corrected_transaction["transaction_type"] == "credit"


def test_missing_transaction_raises_lookup_error() -> None:
    stored = _stored_response()

    correction = TransactionCorrectionRequest(
        debit="100.00",
    )

    with pytest.raises(
        LookupError,
        match="Transaction was not found",
    ):
        apply_transaction_correction(
            statement_id="statement-123",
            stored_response=stored,
            transaction_index=999,
            correction=correction,
        )


def test_reconciled_statement_keeps_metadata_review_status() -> None:
    stored = _stored_response()

    stored["result"]["metadata"]["review_status"] = (
        "review_required"
    )

    stored["result"]["metadata"]["metadata_warnings"] = [
        "bank_name_missing",
    ]

    stored["result"]["warnings"] = [
        "statement_closing_balance_mismatch",
        "bank_name_missing",
    ]

    correction = TransactionCorrectionRequest(
        debit="100.00",
    )

    (
        updated,
        _,
        _,
    ) = apply_transaction_correction(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        correction=correction,
    )

    result = updated["result"]

    assert result["reconciliation"]["status"] == "reconciled"
    assert result["is_reconciled"] is True
    assert result["processing_status"] == "review_required"
    assert result["requires_review"] is True
    assert updated["processing_status"] == "review_required"

def test_date_correction_clears_stale_validation_warning() -> None:
    stored = _stored_response()

    transaction = stored["result"]["transactions"][0]

    transaction["transaction_date"] = None
    transaction["raw_date"] = "13/08/2026"
    transaction["status"] = "invalid"
    transaction["warnings"] = [
        "transaction_date_unrecognized",
    ]

    original_source = deepcopy(
        transaction["source"]
    )

    correction = TransactionCorrectionRequest(
        transaction_date="2026-08-13",
        reason="Corrected from original statement date.",
    )

    (
        updated,
        corrected_transaction,
        corrected_fields,
    ) = apply_transaction_correction(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        correction=correction,
    )

    assert corrected_fields == [
        "transaction_date"
    ]

    assert (
        corrected_transaction["transaction_date"]
        == "2026-08-13"
    )

    assert (
        corrected_transaction["raw_date"]
        == "13/08/2026"
    )

    assert (
        corrected_transaction["source"]
        == original_source
    )

    assert (
        "transaction_date_unrecognized"
        not in corrected_transaction["warnings"]
    )

    assert (
        corrected_transaction["status"]
        == "valid"
    )

    history = updated[
        "result"
    ]["correction_history"]

    assert (
        history[-1]["changes"][
            "transaction_date"
        ]["original_value"]
        is None
    )

    assert (
        history[-1]["changes"][
            "transaction_date"
        ]["corrected_value"]
        == "2026-08-13"
    )