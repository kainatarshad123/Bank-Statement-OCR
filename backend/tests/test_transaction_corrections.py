from __future__ import annotations

from copy import deepcopy

import pytest

from backend.app.schemas.corrections import (
    TransactionAdditionRequest,
    TransactionCorrectionRequest,
    TransactionDeletionRequest,
)
from backend.app.services.transaction_corrections import (
    apply_transaction_addition,
    apply_transaction_correction,
    apply_transaction_deletion,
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

def test_add_transaction_appends_manual_transaction() -> None:
    stored = _stored_response()

    original_sources = [
        deepcopy(transaction["source"])
        for transaction in stored["result"]["transactions"]
    ]

    addition = TransactionAdditionRequest(
        transaction_date="2026-08-03",
        description="Manual adjustment",
        credit="25.00",
        balance="975.00",
        reason="Transaction was missing from extraction.",
    )

    (
        updated,
        added_transaction,
    ) = apply_transaction_addition(
        statement_id="statement-123",
        stored_response=stored,
        addition=addition,
    )

    result = updated["result"]

    assert added_transaction["transaction_index"] == 3

    assert (
        added_transaction["transaction_date"]
        == "2026-08-03"
    )

    assert (
        added_transaction["description"]
        == "Manual adjustment"
    )

    assert added_transaction["debit"] is None
    assert added_transaction["credit"] == "25.00"
    assert added_transaction["amount"] == "25.00"

    assert (
        added_transaction["transaction_type"]
        == "credit"
    )

    assert (
        added_transaction["source"]["extraction_method"]
        == "manual"
    )

    assert (
        added_transaction["source"]["page_number"]
        == 0
    )

    assert (
        added_transaction["source"]["bounding_box"][
            "coordinate_origin"
        ]
        == "manual"
    )

    assert (
        added_transaction["source"]["source_text"]
        == "Manually added by reviewer."
    )

    assert (
        added_transaction["source"]["confidence"]
        == 1.0
    )

    assert added_transaction["raw_date"] is None

    assert (
        added_transaction["raw_description"]
        is None
    )

    assert added_transaction["raw_amount"] is None

    assert result["transaction_count"] == 3

    assert len(
        result["transactions"]
    ) == 3

    assert (
        result["transactions"][0]["source"]
        == original_sources[0]
    )

    assert (
        result["transactions"][1]["source"]
        == original_sources[1]
    )

    history = result["correction_history"]

    assert len(history) == 1

    assert history[0]["operation"] == "add"

    assert (
        history[0]["transaction_index"]
        == 3
    )

    assert (
        history[0][
            "insert_after_transaction_index"
        ]
        is None
    )

    assert (
        history[0]["changes"]["credit"][
            "original_value"
        ]
        is None
    )

    assert (
        history[0]["changes"]["credit"][
            "corrected_value"
        ]
        == "25.00"
    )


def test_add_transaction_inserts_and_reindexes() -> None:
    stored = _stored_response()

    original_refund_source = deepcopy(
        stored["result"]["transactions"][1][
            "source"
        ]
    )

    stored["result"]["correction_history"] = [
        {
            "correction_id": "existing-correction",
            "transaction_index": 2,
            "corrected_fields": [
                "description"
            ],
            "changes": {},
            "reason": None,
            "corrected_at": (
                "2026-08-12T00:00:00+00:00"
            ),
        }
    ]

    addition = TransactionAdditionRequest(
        transaction_date="2026-08-01",
        description="Missing deposit",
        credit="25.00",
        balance="925.00",
        insert_after_transaction_index=1,
    )

    (
        updated,
        added_transaction,
    ) = apply_transaction_addition(
        statement_id="statement-123",
        stored_response=stored,
        addition=addition,
    )

    transactions = updated[
        "result"
    ]["transactions"]

    assert [
        transaction["transaction_index"]
        for transaction in transactions
    ] == [
        1,
        2,
        3,
    ]

    assert [
        transaction["description"]
        for transaction in transactions
    ] == [
        "Utility payment",
        "Missing deposit",
        "Refund",
    ]

    assert (
        added_transaction["transaction_index"]
        == 2
    )

    assert (
        transactions[2]["source"]
        == original_refund_source
    )

    history = updated[
        "result"
    ]["correction_history"]

    assert (
        history[0]["correction_id"]
        == "existing-correction"
    )

    assert (
        history[0]["transaction_index"]
        == 3
    )

    assert history[-1]["operation"] == "add"

    assert (
        history[-1]["transaction_index"]
        == 2
    )

    assert (
        history[-1][
            "insert_after_transaction_index"
        ]
        == 1
    )


def test_add_transaction_can_insert_at_beginning() -> None:
    stored = _stored_response()

    stored["result"]["correction_history"] = [
        {
            "correction_id": "old-correction",
            "transaction_index": 1,
            "corrected_fields": [
                "description"
            ],
            "changes": {},
            "reason": None,
            "corrected_at": (
                "2026-08-12T00:00:00+00:00"
            ),
        }
    ]

    addition = TransactionAdditionRequest(
        transaction_date="2026-08-01",
        description="Opening missing credit",
        credit="50.00",
        balance="1050.00",
        insert_after_transaction_index=0,
    )

    (
        updated,
        added_transaction,
    ) = apply_transaction_addition(
        statement_id="statement-123",
        stored_response=stored,
        addition=addition,
    )

    transactions = updated[
        "result"
    ]["transactions"]

    assert (
        added_transaction["transaction_index"]
        == 1
    )

    assert [
        transaction["description"]
        for transaction in transactions
    ] == [
        "Opening missing credit",
        "Utility payment",
        "Refund",
    ]

    assert [
        transaction["transaction_index"]
        for transaction in transactions
    ] == [
        1,
        2,
        3,
    ]

    history = updated[
        "result"
    ]["correction_history"]

    assert (
        history[0]["transaction_index"]
        == 2
    )

    assert history[-1]["operation"] == "add"

    assert (
        history[-1][
            "insert_after_transaction_index"
        ]
        == 0
    )


def test_add_transaction_missing_anchor_raises_lookup_error() -> None:
    stored = _stored_response()

    addition = TransactionAdditionRequest(
        transaction_date="2026-08-03",
        description="Missing transaction",
        debit="25.00",
        insert_after_transaction_index=999,
    )

    with pytest.raises(
        LookupError,
        match=(
            "Insertion anchor transaction "
            "was not found"
        ),
    ):
        apply_transaction_addition(
            statement_id="statement-123",
            stored_response=stored,
            addition=addition,
        )


def test_addition_request_rejects_debit_and_credit() -> None:
    with pytest.raises(
        ValueError,
        match="cannot contain both",
    ):
        TransactionAdditionRequest(
            transaction_date="2026-08-03",
            description="Invalid transaction",
            debit="10.00",
            credit="10.00",
        )


def test_add_transaction_rejects_invalid_iso_date() -> None:
    stored = _stored_response()

    addition = TransactionAdditionRequest(
        transaction_date="03/08/2026",
        description="Invalid date transaction",
        debit="10.00",
    )

    with pytest.raises(
        ValueError,
        match="YYYY-MM-DD",
    ):
        apply_transaction_addition(
            statement_id="statement-123",
            stored_response=stored,
            addition=addition,
        )


def test_add_transaction_reruns_reconciliation() -> None:
    stored = _stored_response()

    stored["processing_status"] = "completed"

    stored["result"]["processing_status"] = (
        "completed"
    )

    stored["result"]["requires_review"] = False

    stored["result"]["is_reconciled"] = True

    stored["result"]["reconciliation"] = {
        "status": "reconciled",
        "warnings": [],
    }

    stored["result"]["warnings"] = []

    stored["warnings"] = []

    addition = TransactionAdditionRequest(
        transaction_date="2026-08-03",
        description="New debit",
        debit="25.00",
        balance="925.00",
    )

    (
        updated,
        _,
    ) = apply_transaction_addition(
        statement_id="statement-123",
        stored_response=stored,
        addition=addition,
    )

    result = updated["result"]

    assert (
        result["reconciliation"]["status"]
        == "not_reconciled"
    )

    assert result["is_reconciled"] is False

    assert (
        result["processing_status"]
        == "review_required"
    )

    assert result["requires_review"] is True

    assert (
        updated["processing_status"]
        == "review_required"
    )

def test_delete_transaction_removes_row_and_reindexes() -> None:
    stored = _stored_response()

    original_first_source = deepcopy(
        stored["result"]["transactions"][0]["source"]
    )

    deletion = TransactionDeletionRequest(
        reason="Duplicate transaction.",
    )

    (
        updated,
        deleted_transaction,
    ) = apply_transaction_deletion(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        deletion=deletion,
    )

    result = updated["result"]
    transactions = result["transactions"]

    assert (
        deleted_transaction["transaction_index"]
        == 1
    )

    assert (
        deleted_transaction["description"]
        == "Utility payment"
    )

    assert (
        deleted_transaction["source"]
        == original_first_source
    )

    assert len(transactions) == 1
    assert result["transaction_count"] == 1

    assert (
        transactions[0]["transaction_index"]
        == 1
    )

    assert (
        transactions[0]["description"]
        == "Refund"
    )

    assert (
        stored["result"]["transaction_count"]
        == 2
    )

    assert len(
        stored["result"]["transactions"]
    ) == 2


def test_delete_transaction_repairs_existing_history_indexes() -> None:
    stored = _stored_response()

    stored["result"]["correction_history"] = [
        {
            "correction_id": "deleted-row-history",
            "operation": "edit",
            "transaction_index": 1,
            "corrected_fields": [
                "description"
            ],
            "changes": {},
            "reason": None,
            "corrected_at": (
                "2026-08-12T00:00:00+00:00"
            ),
        },
        {
            "correction_id": "later-row-history",
            "operation": "edit",
            "transaction_index": 2,
            "corrected_fields": [
                "balance"
            ],
            "changes": {},
            "reason": None,
            "corrected_at": (
                "2026-08-12T00:01:00+00:00"
            ),
        },
    ]

    deletion = TransactionDeletionRequest()

    (
        updated,
        _,
    ) = apply_transaction_deletion(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=1,
        deletion=deletion,
    )

    history = updated[
        "result"
    ]["correction_history"]

    deleted_row_history = history[0]
    later_row_history = history[1]

    assert (
        deleted_row_history["correction_id"]
        == "deleted-row-history"
    )

    assert (
        deleted_row_history["transaction_index"]
        is None
    )

    assert (
        deleted_row_history[
            "deleted_transaction_index"
        ]
        == 1
    )

    assert (
        deleted_row_history[
            "transaction_deleted"
        ]
        is True
    )

    assert (
        later_row_history["correction_id"]
        == "later-row-history"
    )

    assert (
        later_row_history["transaction_index"]
        == 1
    )


def test_delete_transaction_writes_audit_record() -> None:
    stored = _stored_response()

    deletion = TransactionDeletionRequest(
        reason="Reviewer confirmed duplicate.",
    )

    (
        updated,
        deleted_transaction,
    ) = apply_transaction_deletion(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=2,
        deletion=deletion,
    )

    history = updated[
        "result"
    ]["correction_history"]

    assert len(history) == 1

    audit = history[0]

    assert audit["operation"] == "delete"

    assert (
        audit["transaction_index"]
        is None
    )

    assert (
        audit["deleted_transaction_index"]
        == 2
    )

    assert (
        audit["deleted_transaction"]
        == deleted_transaction
    )

    assert (
        audit["deleted_transaction"][
            "description"
        ]
        == "Refund"
    )

    assert (
        audit["reason"]
        == "Reviewer confirmed duplicate."
    )

    assert isinstance(
        audit["correction_id"],
        str,
    )

    assert audit["correction_id"]

    assert isinstance(
        audit["corrected_at"],
        str,
    )

    assert audit["corrected_at"]


def test_delete_transaction_reruns_reconciliation() -> None:
    stored = _stored_response()

    stored["result"]["transactions"][0][
        "balance"
    ] = "850.00"

    stored["result"]["metadata"][
        "closing_balance"
    ] = {
        "value": "850.00",
    }

    stored["result"]["reconciliation"] = {
        "status": "not_reconciled",
        "warnings": [
            "statement_closing_balance_mismatch",
        ],
    }

    stored["result"]["is_reconciled"] = False
    stored["result"]["requires_review"] = True

    stored["result"]["processing_status"] = (
        "review_required"
    )

    stored["processing_status"] = (
        "review_required"
    )

    deletion = TransactionDeletionRequest(
        reason="Refund row was duplicated by OCR.",
    )

    (
        updated,
        _,
    ) = apply_transaction_deletion(
        statement_id="statement-123",
        stored_response=stored,
        transaction_index=2,
        deletion=deletion,
    )

    result = updated["result"]

    assert (
        result["reconciliation"]["status"]
        == "reconciled"
    )

    assert result["is_reconciled"] is True

    assert (
        result["processing_status"]
        == "completed"
    )

    assert result["requires_review"] is False

    assert (
        updated["processing_status"]
        == "completed"
    )

    assert (
        "statement_closing_balance_mismatch"
        not in result["warnings"]
    )


def test_delete_missing_transaction_raises_lookup_error() -> None:
    stored = _stored_response()

    deletion = TransactionDeletionRequest()

    with pytest.raises(
        LookupError,
        match="Transaction was not found",
    ):
        apply_transaction_deletion(
            statement_id="statement-123",
            stored_response=stored,
            transaction_index=999,
            deletion=deletion,
        )


def test_delete_transaction_rejects_invalid_index() -> None:
    stored = _stored_response()

    deletion = TransactionDeletionRequest()

    with pytest.raises(
        ValueError,
        match=(
            "transaction_index must be at least 1"
        ),
    ):
        apply_transaction_deletion(
            statement_id="statement-123",
            stored_response=stored,
            transaction_index=0,
            deletion=deletion,
        )
