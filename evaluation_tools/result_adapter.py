from __future__ import annotations

from typing import Any


def get_result_payload(data: dict[str, Any]) -> dict[str, Any]:
    result = data.get("result")

    if isinstance(result, dict):
        return result

    return data


def get_metadata_value(value: Any) -> Any:
    if isinstance(value, dict) and "value" in value:
        return value["value"]

    return value


def get_primary_language(
    metadata: dict[str, Any],
) -> str | None:
    languages = metadata.get("languages")

    if isinstance(languages, dict):
        languages = languages.get("value")

    if isinstance(languages, list) and languages:
        first_language = languages[0]

        if isinstance(first_language, dict):
            extracted = get_metadata_value(first_language)

            if extracted is None:
                return None

            return str(extracted)

        return str(first_language)

    if isinstance(languages, str):
        return languages

    return None


def adapt_transaction(
    transaction: dict[str, Any],
) -> dict[str, Any]:
    source = transaction.get("source") or {}

    if not isinstance(source, dict):
        source = {}

    return {
        "transaction_index": transaction.get(
            "transaction_index"
        ),
        "transaction_date": transaction.get(
            "transaction_date"
        ),
        "raw_date": transaction.get("raw_date"),
        "description": transaction.get("description"),
        "raw_description": transaction.get(
            "raw_description"
        ),
        "transaction_type": transaction.get(
            "transaction_type"
        ),
        "amount": transaction.get("amount"),
        "debit": transaction.get("debit"),
        "credit": transaction.get("credit"),
        "balance": transaction.get("balance"),
        "currency": transaction.get("currency"),
        "page_number": source.get("page_number"),
        "bounding_box": source.get("bounding_box"),
        "warnings": transaction.get("warnings") or [],
        "confidence": transaction.get("confidence"),
        "status": transaction.get("status"),
    }


def adapt_processing_result(
    data: dict[str, Any],
) -> dict[str, Any]:
    result = get_result_payload(data)
    metadata = result.get("metadata") or {}

    if not isinstance(metadata, dict):
        metadata = {}

    transactions = result.get("transactions") or []

    if not isinstance(transactions, list):
        transactions = []

    adapted_transactions = [
        adapt_transaction(transaction)
        for transaction in transactions
        if isinstance(transaction, dict)
    ]

    return {
        "bank_name": get_metadata_value(
            metadata.get("bank_name")
        ),
        "account_holder": get_metadata_value(
            metadata.get("account_holder_name")
        ),
        "masked_account_number": get_metadata_value(
            metadata.get("masked_account_number")
        ),
        "account_type": get_metadata_value(
            metadata.get("account_type")
        ),
        "country": get_metadata_value(
            metadata.get("country_code")
        ),
        "language": get_primary_language(metadata),
        "statement_start_date": get_metadata_value(
            metadata.get("statement_start_date")
        ),
        "statement_end_date": get_metadata_value(
            metadata.get("statement_end_date")
        ),
        "currency": get_metadata_value(
            metadata.get("currency")
        ),
        "opening_balance": get_metadata_value(
            metadata.get("opening_balance")
        ),
        "closing_balance": get_metadata_value(
            metadata.get("closing_balance")
        ),
        "processing_status": result.get(
            "processing_status"
        ),
        "is_reconciled": result.get("is_reconciled"),
        "transaction_count": result.get(
            "transaction_count",
            len(adapted_transactions),
        ),
        "transactions": adapted_transactions,
        "warnings": result.get("warnings") or [],
    }
