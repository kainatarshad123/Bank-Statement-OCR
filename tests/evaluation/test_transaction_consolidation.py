from __future__ import annotations

from experiments.reconciliation.consolidate_transactions import (
    consolidate_transactions,
)


def ledger(
    sequence: int,
    date: str,
    *,
    debit: str | None = None,
    credit: str | None = None,
    balance: str,
    description: str,
) -> dict:
    return {
        "sequence_number": sequence,
        "transaction_date": date,
        "debit": debit,
        "credit": credit,
        "running_balance": balance,
        "raw_description": description,
        "cleaned_description": description,
        "page_number": 1,
    }


def detail(
    sequence: int,
    date: str,
    *,
    debit: str | None = None,
    credit: str | None = None,
    description: str,
) -> dict:
    return {
        "sequence_number": sequence,
        "transaction_date": date,
        "debit": debit,
        "credit": credit,
        "running_balance": None,
        "raw_description": description,
        "cleaned_description": description,
        "page_number": 2,
    }


def test_ledger_rows_are_preserved() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="POS PURCHASE",
            )
        ]
    )

    assert result[
        "ledger_transaction_count"
    ] == 1

    assert len(result["transactions"]) == 1


def test_exact_detail_duplicate_is_removed() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="POS PURCHASE",
            ),
            detail(
                2,
                "10/02",
                debit="4.23",
                description=(
                    "POS PURCHASE WAL-MART"
                ),
            ),
        ]
    )

    assert len(result["transactions"]) == 1
    assert result["exact_duplicate_count"] == 1
    assert result["unmatched_detail_count"] == 0


def test_richer_description_is_preserved() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="POS PURCHASE",
            ),
            detail(
                2,
                "10/02",
                debit="4.23",
                description=(
                    "POS PURCHASE WAL-MART WICHITA"
                ),
            ),
        ]
    )

    transaction = result["transactions"][0]

    assert transaction["raw_description"] == (
        "POS PURCHASE WAL-MART WICHITA"
    )


def test_credit_duplicate_is_detected() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/03",
                credit="763.01",
                balance="828.74",
                description="PREAUTHORIZED CREDIT",
            ),
            detail(
                2,
                "10/03",
                credit="763.01",
                description=(
                    "PREAUTHORIZED CREDIT PAYROLL"
                ),
            ),
        ]
    )

    assert result["exact_duplicate_count"] == 1


def test_decimal_shift_error_is_corrected() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "11/09",
                credit="26.00",
                balance="598.71",
                description="INTEREST CREDIT",
            ),
            detail(
                2,
                "11/09",
                credit="0.26",
                description="INTEREST CREDIT",
            ),
        ]
    )

    transaction = result["transactions"][0]

    assert transaction["credit"] == "0.26"
    assert transaction["signed_amount"] == "0.26"
    assert (
        transaction[
            "amount_correction_applied"
        ]
        is True
    )

    assert result["corrected_amount_count"] == 1


def test_different_transaction_side_is_not_duplicate() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="TEST",
            ),
            detail(
                2,
                "10/02",
                credit="4.23",
                description="TEST",
            ),
        ]
    )

    assert result["exact_duplicate_count"] == 0
    assert result["unmatched_detail_count"] == 1


def test_different_date_is_not_duplicate() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="TEST",
            ),
            detail(
                2,
                "10/03",
                debit="4.23",
                description="TEST",
            ),
        ]
    )

    assert result["unmatched_detail_count"] == 1


def test_unmatched_detail_is_not_added_to_ledger() -> None:
    result = consolidate_transactions(
        [
            ledger(
                1,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="TEST",
            ),
            detail(
                2,
                "10/07",
                debit="31.57",
                description="HOME DEPOT",
            ),
        ]
    )

    assert len(result["transactions"]) == 1
    assert result["unmatched_detail_count"] == 1


def test_unmatched_detail_generates_warning() -> None:
    result = consolidate_transactions(
        [
            detail(
                9,
                "10/07",
                debit="31.57",
                description="HOME DEPOT",
            )
        ]
    )

    assert result["warnings"] == [
        "unmatched_detail_transaction_"
        "at_sequence_9"
    ]


def test_sequence_numbers_are_rebuilt() -> None:
    result = consolidate_transactions(
        [
            ledger(
                7,
                "10/02",
                debit="4.23",
                balance="65.73",
                description="FIRST",
            ),
            ledger(
                12,
                "10/03",
                credit="10.00",
                balance="75.73",
                description="SECOND",
            ),
        ]
    )

    assert [
        transaction["sequence_number"]
        for transaction in result[
            "transactions"
        ]
    ] == [1, 2]
