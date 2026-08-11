from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Iterable

from experiments.reconciliation.reconciliation_schema import (
    TransactionBalanceCheck,
)
from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
)


DEFAULT_BALANCE_TOLERANCE = Decimal("0.01")
ZERO = Decimal("0.00")
MONEY_PLACES = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_PLACES)


def _to_decimal(
    value: Decimal | str | int | float | None,
    *,
    field_name: str,
) -> Decimal | None:
    if value is None:
        return None

    if isinstance(value, Decimal):
        return _money(value)

    try:
        return _money(Decimal(str(value).strip()))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(
            f"{field_name} must be a valid decimal value."
        ) from error


def validate_running_balances(
    transactions: Iterable[NormalizedTransaction],
    *,
    opening_balance: Decimal | str | int | float | None,
    tolerance: Decimal = DEFAULT_BALANCE_TOLERANCE,
) -> list[TransactionBalanceCheck]:
    if tolerance < ZERO:
        raise ValueError("tolerance cannot be negative.")

    previous_balance = _to_decimal(
        opening_balance,
        field_name="opening_balance",
    )
    checks: list[TransactionBalanceCheck] = []

    for transaction in transactions:
        transaction_index = transaction.transaction_index
        reported_balance = transaction.balance

        if transaction.debit is None and transaction.credit is None:
            checks.append(
                TransactionBalanceCheck(
                    transaction_index=transaction_index,
                    expected_balance=None,
                    reported_balance=reported_balance,
                    difference=None,
                    status="not_checked",
                    warning=(
                        "transaction_amount_missing_"
                        f"at_index_{transaction_index}"
                    ),
                )
            )
            if reported_balance is not None:
                previous_balance = _money(reported_balance)
            continue

        if previous_balance is None:
            checks.append(
                TransactionBalanceCheck(
                    transaction_index=transaction_index,
                    expected_balance=None,
                    reported_balance=reported_balance,
                    difference=None,
                    status="not_checked",
                    warning=(
                        "previous_balance_unavailable_"
                        f"at_index_{transaction_index}"
                    ),
                )
            )
            if reported_balance is not None:
                previous_balance = _money(reported_balance)
            continue

        debit = transaction.debit if transaction.debit is not None else ZERO
        credit = transaction.credit if transaction.credit is not None else ZERO
        expected_balance = _money(previous_balance + credit - debit)

        if reported_balance is None:
            checks.append(
                TransactionBalanceCheck(
                    transaction_index=transaction_index,
                    expected_balance=expected_balance,
                    reported_balance=None,
                    difference=None,
                    status="not_checked",
                    warning=(
                        "reported_balance_missing_"
                        f"at_index_{transaction_index}"
                    ),
                )
            )
            previous_balance = expected_balance
            continue

        normalized_reported = _money(reported_balance)
        difference = _money(expected_balance - normalized_reported)

        if abs(difference) <= tolerance:
            status = "matched"
            warning = None
        else:
            status = "mismatched"
            warning = (
                "running_balance_mismatch_"
                f"at_index_{transaction_index}"
            )

        checks.append(
            TransactionBalanceCheck(
                transaction_index=transaction_index,
                expected_balance=expected_balance,
                reported_balance=normalized_reported,
                difference=difference,
                status=status,
                warning=warning,
            )
        )
        previous_balance = normalized_reported

    return checks


def count_balance_check_statuses(
    checks: Iterable[TransactionBalanceCheck],
) -> tuple[int, int, int]:
    checked = 0
    matched = 0
    mismatched = 0

    for check in checks:
        if check.status == "matched":
            checked += 1
            matched += 1
        elif check.status == "mismatched":
            checked += 1
            mismatched += 1

    return checked, matched, mismatched