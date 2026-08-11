"""Repository functions for statement database persistence."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from backend.app.db.models import StatementRecord


def create_statement_record(
    database: Session,
    *,
    statement_id: str,
    original_filename: str,
    stored_filename: str,
    content_type: str,
    file_size_bytes: int,
    sha256: str,
    uploaded_at: datetime,
) -> StatementRecord:
    """Create and persist one uploaded-statement record."""

    existing_record = get_statement_record(
        database,
        statement_id,
    )

    if existing_record is not None:
        raise ValueError(
            "Statement record already exists."
        )

    record = StatementRecord(
        statement_id=statement_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        content_type=content_type,
        file_size_bytes=file_size_bytes,
        sha256=sha256,
        status="uploaded",
        uploaded_at=uploaded_at,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    return record


def get_statement_record(
    database: Session,
    statement_id: str,
) -> StatementRecord | None:
    """Retrieve one statement record by its public identifier."""

    query = select(StatementRecord).where(
        StatementRecord.statement_id == statement_id
    )

    return database.scalar(query)


def list_statement_records(
    database: Session,
    *,
    limit: int = 50,
    offset: int = 0,
    status_filter: str | None = None,
) -> list[StatementRecord]:
    """Return uploaded statements ordered from newest to oldest."""

    query = select(StatementRecord)

    if status_filter:
        query = query.where(
            StatementRecord.status == status_filter
        )

    query = (
        query.order_by(
            desc(StatementRecord.uploaded_at),
            desc(StatementRecord.created_at),
        )
        .offset(offset)
        .limit(limit)
    )

    return list(
        database.scalars(query).all()
    )


def count_statement_records(
    database: Session,
    *,
    status_filter: str | None = None,
) -> int:
    """Count stored statement records."""

    query = select(StatementRecord)

    if status_filter:
        query = query.where(
            StatementRecord.status == status_filter
        )

    return len(
        database.scalars(query).all()
    )


def delete_statement_record(
    database: Session,
    statement_id: str,
) -> bool:
    """Delete one statement database record."""

    statement = get_statement_record(
        database,
        statement_id,
    )

    if statement is None:
        return False

    database.execute(
        delete(StatementRecord).where(
            StatementRecord.statement_id
            == statement_id
        )
    )

    database.commit()

    return True


def update_statement_processing_result(
    database: Session,
    *,
    statement_id: str,
    processing_status: str,
    result: dict[str, Any],
) -> StatementRecord:
    """Persist processing state and the safe structured result."""

    record = get_statement_record(
        database,
        statement_id,
    )

    if record is None:
        raise LookupError(
            "Statement record not found."
        )

    extracted_result = result.get("result")

    result_payload = (
        extracted_result
        if isinstance(extracted_result, dict)
        else result
    )

    extraction_route = _find_nested_value(
        result_payload,
        "extraction_route",
    )

    if extraction_route is None:
        routing = result.get(
            "extraction_routing"
        )

        if isinstance(routing, dict):
            extraction_route = routing.get(
                "route"
            )

    transaction_count = _find_transaction_count(
        result_payload,
    )

    reconciliation_status = _find_nested_value(
        result_payload,
        "reconciliation_status",
    )

    if reconciliation_status is None:
        reconciliation = result_payload.get(
            "reconciliation"
        )

        if isinstance(reconciliation, dict):
            reconciliation_status = (
                reconciliation.get("status")
            )

    warnings = _find_warnings(
        result_payload
    )

    error_code = _find_error_code(
        result
    )

    record.status = processing_status
    record.processing_status = processing_status
    record.extraction_route = _string_or_none(
        extraction_route
    )
    record.transaction_count = transaction_count
    record.reconciliation_status = (
        _string_or_none(
            reconciliation_status
        )
    )
    record.warnings_json = json.dumps(
        warnings,
        ensure_ascii=False,
    )
    record.error_code = _string_or_none(
        error_code
    )
    record.result_json = json.dumps(
        result,
        ensure_ascii=False,
        default=str,
    )

    database.commit()
    database.refresh(record)

    return record


def load_statement_result(
    record: StatementRecord,
) -> dict[str, Any] | None:
    """Deserialize a stored statement result."""

    if record.result_json is None:
        return None

    try:
        loaded_result = json.loads(
            record.result_json
        )
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Stored statement result is invalid."
        ) from exc

    if not isinstance(
        loaded_result,
        dict,
    ):
        raise RuntimeError(
            "Stored statement result has an invalid structure."
        )

    return loaded_result


def load_statement_warnings(
    record: StatementRecord,
) -> list[str]:
    """Deserialize warnings stored for one statement."""

    if not record.warnings_json:
        return []

    try:
        warnings = json.loads(
            record.warnings_json
        )
    except json.JSONDecodeError:
        return []

    if not isinstance(warnings, list):
        return []

    return [
        str(warning)
        for warning in warnings
    ]


def _find_nested_value(
    data: dict[str, Any],
    key: str,
) -> Any:
    """Find a key recursively inside dictionaries and lists."""

    if key in data:
        return data[key]

    for value in data.values():
        if isinstance(value, dict):
            found_value = _find_nested_value(
                value,
                key,
            )

            if found_value is not None:
                return found_value

        if isinstance(value, list):
            for item in value:
                if not isinstance(item, dict):
                    continue

                found_value = _find_nested_value(
                    item,
                    key,
                )

                if found_value is not None:
                    return found_value

    return None


def _find_transaction_count(
    result: dict[str, Any],
) -> int | None:
    """Determine the extracted transaction count."""

    direct_count = _find_nested_value(
        result,
        "transaction_count",
    )

    if isinstance(direct_count, int):
        return direct_count

    transactions = _find_nested_value(
        result,
        "transactions",
    )

    if isinstance(transactions, list):
        return len(transactions)

    return None


def _find_warnings(
    result: dict[str, Any],
) -> list[Any]:
    """Return warnings from the processing result."""

    warnings = _find_nested_value(
        result,
        "warnings",
    )

    if isinstance(warnings, list):
        return warnings

    return []


def _find_error_code(
    result: dict[str, Any],
) -> Any:
    """Return a safe error code when processing failed."""

    error = result.get("error")

    if isinstance(error, dict):
        return error.get("code")

    return None


def _string_or_none(
    value: Any,
) -> str | None:
    """Convert supported values into strings."""

    if value is None:
        return None

    return str(value)