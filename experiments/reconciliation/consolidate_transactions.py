from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, InvalidOperation
from typing import Any


TransactionRecord = dict[str, Any]

ZERO = Decimal("0.00")
MONEY_PLACES = Decimal("0.01")


def _decimal(
    value: Any,
) -> Decimal | None:
    if value is None:
        return None

    try:
        return Decimal(str(value)).quantize(
            MONEY_PLACES
        )
    except (InvalidOperation, ValueError):
        return None


def _transaction_side(
    transaction: TransactionRecord,
) -> str | None:
    if _decimal(transaction.get("debit")) is not None:
        return "debit"

    if _decimal(transaction.get("credit")) is not None:
        return "credit"

    return None


def _transaction_amount(
    transaction: TransactionRecord,
) -> Decimal | None:
    debit = _decimal(transaction.get("debit"))

    if debit is not None:
        return debit

    return _decimal(transaction.get("credit"))


def _is_ledger_row(
    transaction: TransactionRecord,
) -> bool:
    running_balance = _decimal(
        transaction.get("running_balance")
    )

    if running_balance is None:
        return False

    amount_interpretation = transaction.get(
        "amount_interpretation"
    )

    if amount_interpretation in {
        "debit",
        "credit",
    }:
        return False

    return True


def _descriptions_are_compatible(
    ledger: TransactionRecord,
    detail: TransactionRecord,
) -> bool:
    ledger_text = str(
        ledger.get("raw_description") or ""
    ).upper()

    detail_text = str(
        detail.get("raw_description") or ""
    ).upper()

    if not ledger_text or not detail_text:
        return True

    compact_ledger = "".join(
        character
        for character in ledger_text
        if character.isalnum()
    )

    compact_detail = "".join(
        character
        for character in detail_text
        if character.isalnum()
    )

    if not compact_ledger or not compact_detail:
        return True

    return (
        compact_ledger in compact_detail
        or compact_detail in compact_ledger
        or any(
            token in compact_detail
            for token in compact_ledger.split()
            if len(token) >= 4
        )
    )


def _exact_match(
    ledger: TransactionRecord,
    detail: TransactionRecord,
) -> bool:
    return (
        ledger.get("transaction_date")
        == detail.get("transaction_date")
        and _transaction_side(ledger)
        == _transaction_side(detail)
        and _transaction_amount(ledger)
        == _transaction_amount(detail)
        and _descriptions_are_compatible(
            ledger,
            detail,
        )
    )


def _decimal_shift_match(
    ledger: TransactionRecord,
    detail: TransactionRecord,
) -> bool:
    if (
        ledger.get("transaction_date")
        != detail.get("transaction_date")
    ):
        return False

    if (
        _transaction_side(ledger)
        != _transaction_side(detail)
    ):
        return False

    ledger_amount = _transaction_amount(ledger)
    detail_amount = _transaction_amount(detail)

    if ledger_amount is None or detail_amount is None:
        return False

    return (
        ledger_amount
        == detail_amount * Decimal("100")
        and _descriptions_are_compatible(
            ledger,
            detail,
        )
    )


def _enrich_description(
    ledger: TransactionRecord,
    detail: TransactionRecord,
) -> None:
    detail_description = str(
        detail.get("raw_description") or ""
    ).strip()

    ledger_description = str(
        ledger.get("raw_description") or ""
    ).strip()

    if (
        detail_description
        and len(detail_description)
        > len(ledger_description)
    ):
        ledger["raw_description"] = (
            detail_description
        )
        ledger["cleaned_description"] = (
            detail_description
        )


def _apply_amount_correction(
    ledger: TransactionRecord,
    detail: TransactionRecord,
) -> None:
    side = _transaction_side(detail)
    amount = _transaction_amount(detail)

    if side is None or amount is None:
        return

    amount_text = format(amount, "f")

    if side == "debit":
        ledger["raw_debit"] = amount_text
        ledger["debit"] = amount_text
        ledger["raw_credit"] = None
        ledger["credit"] = None
        ledger["signed_amount"] = (
            f"-{amount_text}"
        )
    else:
        ledger["raw_credit"] = amount_text
        ledger["credit"] = amount_text
        ledger["raw_debit"] = None
        ledger["debit"] = None
        ledger["signed_amount"] = amount_text

    ledger["raw_amount"] = amount_text
    ledger["amount_correction_applied"] = True
    ledger["amount_correction_source"] = (
        "detail_row_decimal_shift"
    )


def consolidate_transactions(
    transactions: list[TransactionRecord],
) -> dict[str, Any]:
    if not isinstance(transactions, list):
        raise TypeError(
            "transactions must be a list."
        )

    ledger_rows = [
        deepcopy(transaction)
        for transaction in transactions
        if _is_ledger_row(transaction)
    ]

    detail_rows = [
        deepcopy(transaction)
        for transaction in transactions
        if not _is_ledger_row(transaction)
    ]

    matched_detail_indices: set[int] = set()
    exact_duplicate_count = 0
    corrected_amount_count = 0
    warnings: list[str] = []

    # Statements without a running-balance column contain only detail rows.
    # Preserve those rows as canonical transactions instead of discarding them
    # as unmatched merely because no ledger representation exists.
    is_explicit_detail_only_statement = (
        bool(detail_rows)
        and all(
            transaction.get("amount_interpretation") == "explicit_columns"
            for transaction in detail_rows
        )
    )

    if not ledger_rows and is_explicit_detail_only_statement:
        for index, transaction in enumerate(detail_rows, start=1):
            transaction["sequence_number"] = index
            transaction["detail_match_status"] = "detail_only_statement"

        warnings.append("detail_only_statement_preserved")

        return {
            "transactions": detail_rows,
            "ledger_transaction_count": 0,
            "detail_transaction_count": len(detail_rows),
            "exact_duplicate_count": 0,
            "corrected_amount_count": 0,
            "unmatched_detail_count": 0,
            "unmatched_details": [],
            "warnings": warnings,
        }

    for ledger in ledger_rows:
        exact_index: int | None = None
        correction_index: int | None = None

        for index, detail in enumerate(
            detail_rows
        ):
            if index in matched_detail_indices:
                continue

            if _exact_match(ledger, detail):
                exact_index = index
                break

            if (
                correction_index is None
                and _decimal_shift_match(
                    ledger,
                    detail,
                )
            ):
                correction_index = index

        if exact_index is not None:
            detail = detail_rows[exact_index]

            _enrich_description(
                ledger,
                detail,
            )

            ledger["detail_match_status"] = (
                "exact_duplicate"
            )
            ledger["detail_source_page"] = (
                detail.get("page_number")
            )

            matched_detail_indices.add(
                exact_index
            )
            exact_duplicate_count += 1
            continue

        if correction_index is not None:
            detail = detail_rows[
                correction_index
            ]

            _enrich_description(
                ledger,
                detail,
            )
            _apply_amount_correction(
                ledger,
                detail,
            )

            ledger["detail_match_status"] = (
                "ocr_amount_correction"
            )
            ledger["detail_source_page"] = (
                detail.get("page_number")
            )

            matched_detail_indices.add(
                correction_index
            )
            corrected_amount_count += 1

    unmatched_details = [
        detail
        for index, detail in enumerate(
            detail_rows
        )
        if index not in matched_detail_indices
    ]

    for detail in unmatched_details:
        sequence_number = detail.get(
            "sequence_number",
            "unknown",
        )

        warnings.append(
            "unmatched_detail_transaction_"
            f"at_sequence_{sequence_number}"
        )

    for index, transaction in enumerate(
        ledger_rows,
        start=1,
    ):
        transaction["sequence_number"] = index

    return {
        "transactions": ledger_rows,
        "ledger_transaction_count": len(
            ledger_rows
        ),
        "detail_transaction_count": len(
            detail_rows
        ),
        "exact_duplicate_count": (
            exact_duplicate_count
        ),
        "corrected_amount_count": (
            corrected_amount_count
        ),
        "unmatched_detail_count": len(
            unmatched_details
        ),
        "unmatched_details": unmatched_details,
        "warnings": warnings,
    }