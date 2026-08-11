from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Iterable

from experiments.reconciliation.reconciliation_schema import (
    StatementReconciliation,
)
from experiments.reconciliation.validate_running_balances import (
    count_balance_check_statuses,
    validate_running_balances,
)
from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
)


DEFAULT_TOLERANCE = Decimal("0.01")
ZERO = Decimal("0.00")


def _to_decimal(
    value: Decimal | str | int | float | None,
    *,
    field_name: str,
) -> Decimal | None:
    """
    Convert supported balance values to Decimal.

    None is preserved because statement metadata may not contain every
    financial field.
    """

    if value is None:
        return None

    if isinstance(value, Decimal):
        return value

    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as error:
        raise ValueError(
            f"{field_name} must be a valid decimal value."
        ) from error


def _money(
    value: Decimal,
) -> Decimal:
    """
    Normalize a financial value to two decimal places.
    """

    return value.quantize(Decimal("0.01"))


def calculate_transaction_totals(
    transactions: Iterable[NormalizedTransaction],
) -> tuple[Decimal, Decimal, list[str]]:
    """
    Calculate debit and credit totals from normalized transactions.

    Transactions that do not contain a usable debit or credit value are
    retained in the transaction count but produce a review warning.
    """

    total_debits = ZERO
    total_credits = ZERO
    warnings: list[str] = []

    for transaction in transactions:
        if transaction.debit is not None:
            total_debits += transaction.debit
            continue

        if transaction.credit is not None:
            total_credits += transaction.credit
            continue

        warnings.append(
            "transaction_amount_missing_"
            f"at_index_{transaction.transaction_index}"
        )

    return (
        _money(total_debits),
        _money(total_credits),
        warnings,
    )


def _append_unique(
    warnings: list[str],
    warning: str,
) -> None:
    if warning not in warnings:
        warnings.append(warning)


def reconcile_statement_totals(
    transactions: list[NormalizedTransaction],
    *,
    opening_balance: Decimal | str | int | float | None,
    closing_balance: Decimal | str | int | float | None,
    currency: str | None = None,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> StatementReconciliation:
    """
    Reconcile statement totals and transaction-level running balances.

    Statement formula:

        calculated_closing_balance =
            opening_balance + total_credits - total_debits

    Transaction formula:

        expected_running_balance =
            previous_balance + credit - debit
    """

    if not isinstance(transactions, list):
        raise TypeError(
            "transactions must be a list."
        )

    if tolerance < ZERO:
        raise ValueError(
            "tolerance cannot be negative."
        )

    normalized_opening = _to_decimal(
        opening_balance,
        field_name="opening_balance",
    )
    normalized_closing = _to_decimal(
        closing_balance,
        field_name="closing_balance",
    )

    total_debits, total_credits, warnings = (
        calculate_transaction_totals(transactions)
    )

    transaction_currencies = {
        transaction.currency
        for transaction in transactions
        if transaction.currency
    }

    if currency is None and len(transaction_currencies) == 1:
        resolved_currency = next(
            iter(transaction_currencies)
        )
    else:
        resolved_currency = currency

    if len(transaction_currencies) > 1:
        _append_unique(
            warnings,
            "multiple_transaction_currencies_detected",
        )

    if (
        resolved_currency
        and transaction_currencies
        and resolved_currency not in transaction_currencies
    ):
        _append_unique(
            warnings,
            "statement_currency_does_not_match_transactions",
        )

    calculated_closing_balance: Decimal | None = None
    balance_difference: Decimal | None = None

    if normalized_opening is None:
        _append_unique(
            warnings,
            "opening_balance_missing",
        )
    else:
        calculated_closing_balance = _money(
            normalized_opening
            + total_credits
            - total_debits
        )

    if normalized_closing is None:
        _append_unique(
            warnings,
            "closing_balance_missing",
        )

    if (
        calculated_closing_balance is not None
        and normalized_closing is not None
    ):
        balance_difference = _money(
            calculated_closing_balance
            - normalized_closing
        )

    balance_checks = validate_running_balances(
        transactions,
        opening_balance=normalized_opening,
        tolerance=tolerance,
    )

    (
        checked_balance_count,
        matched_balance_count,
        mismatched_balance_count,
    ) = count_balance_check_statuses(balance_checks)

    for check in balance_checks:
        if check.warning:
            _append_unique(
                warnings,
                check.warning,
            )

    statement_balance_mismatch = (
        balance_difference is not None
        and abs(balance_difference) > tolerance
    )

    if statement_balance_mismatch:
        _append_unique(
            warnings,
            "statement_closing_balance_mismatch",
        )

    if (
        statement_balance_mismatch
        or mismatched_balance_count > 0
    ):
        status = "not_reconciled"
    elif warnings:
        status = "review_required"
    else:
        status = "reconciled"

    return StatementReconciliation(
        opening_balance=(
            _money(normalized_opening)
            if normalized_opening is not None
            else None
        ),
        closing_balance=(
            _money(normalized_closing)
            if normalized_closing is not None
            else None
        ),
        calculated_closing_balance=(
            calculated_closing_balance
        ),
        total_debits=total_debits,
        total_credits=total_credits,
        balance_difference=balance_difference,
        transaction_count=len(transactions),
        checked_balance_count=checked_balance_count,
        matched_balance_count=matched_balance_count,
        mismatched_balance_count=mismatched_balance_count,
        status=status,
        currency=resolved_currency,
        balance_checks=balance_checks,
        warnings=warnings,
    )