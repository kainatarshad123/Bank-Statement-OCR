from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from experiments.transactions.normalize_transaction_amounts import (
    NormalizedTransactionAmount,
)
from experiments.transactions.normalize_transaction_balances import (
    NormalizedTransactionBalance,
)
from experiments.transactions.normalize_transaction_dates import (
    NormalizedTransactionDate,
)
from experiments.transactions.normalize_transaction_descriptions import (
    NormalizedTransactionDescription,
)
from experiments.transactions.validate_transaction import (
    calculate_transaction_confidence,
    normalize_transaction_warnings,
    validate_normalized_transaction,
)


def valid_date() -> NormalizedTransactionDate:
    return NormalizedTransactionDate(
        raw_value="10/12/2025",
        normalized_value="2025-10-12",
        year_source="source",
        is_valid=True,
        needs_review=False,
        warning=None,
    )


def valid_description() -> NormalizedTransactionDescription:
    return NormalizedTransactionDescription(
        raw_value="Grocery Store",
        normalized_value="Grocery Store",
        is_valid=True,
        needs_review=False,
        warning=None,
    )


def valid_debit_amount() -> NormalizedTransactionAmount:
    return NormalizedTransactionAmount(
        raw_value="42.50",
        amount=Decimal("42.50"),
        debit=Decimal("42.50"),
        credit=None,
        transaction_type="debit",
        is_valid=True,
        needs_review=False,
        warning=None,
    )


def valid_balance() -> NormalizedTransactionBalance:
    return NormalizedTransactionBalance(
        raw_value="527.46",
        balance=Decimal("527.46"),
        is_valid=True,
        needs_review=False,
        warning=None,
    )


def test_fully_valid_transaction() -> None:
    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=valid_debit_amount(),
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.95,
    )

    assert result.is_valid is True
    assert result.needs_review is False
    assert result.status == "valid"
    assert result.warnings == ()


def test_missing_date_year_requires_review() -> None:
    date_result = replace(
        valid_date(),
        normalized_value=None,
        year_source=None,
        is_valid=True,
        needs_review=True,
        warning="transaction_date_year_missing",
    )

    result = validate_normalized_transaction(
        date_result=date_result,
        description_result=valid_description(),
        amount_result=valid_debit_amount(),
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.95,
    )

    assert result.is_valid is True
    assert result.needs_review is True
    assert result.status == "review_required"
    assert "transaction_date_year_missing" in result.warnings


def test_invalid_description_makes_transaction_invalid() -> None:
    description_result = replace(
        valid_description(),
        normalized_value=None,
        is_valid=False,
        needs_review=True,
        warning="transaction_description_empty",
    )

    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=description_result,
        amount_result=valid_debit_amount(),
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.95,
    )

    assert result.is_valid is False
    assert result.status == "invalid"


def test_invalid_amount_makes_transaction_invalid() -> None:
    amount_result = replace(
        valid_debit_amount(),
        amount=None,
        debit=None,
        transaction_type="unknown",
        is_valid=False,
        needs_review=True,
        warning="transaction_amount_unrecognized",
    )

    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=amount_result,
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.95,
    )

    assert result.is_valid is False
    assert result.status == "invalid"


def test_missing_balance_requires_review_not_invalid() -> None:
    balance_result = replace(
        valid_balance(),
        raw_value="",
        balance=None,
        is_valid=False,
        needs_review=True,
        warning="transaction_balance_missing",
    )

    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=valid_debit_amount(),
        balance_result=balance_result,
        currency="USD",
        source_confidence=0.95,
    )

    assert result.is_valid is True
    assert result.status == "review_required"
    assert "transaction_balance_missing" in result.warnings


def test_missing_currency_requires_review() -> None:
    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=valid_debit_amount(),
        balance_result=valid_balance(),
        currency=None,
        source_confidence=0.95,
    )

    assert result.is_valid is True
    assert result.status == "review_required"
    assert "transaction_currency_missing" in result.warnings


def test_low_source_confidence_requires_review() -> None:
    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=valid_debit_amount(),
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.40,
    )

    assert result.is_valid is True
    assert result.status == "review_required"
    assert "transaction_source_low_confidence" in result.warnings


def test_amount_mismatch_requires_review() -> None:
    amount_result = replace(
        valid_debit_amount(),
        debit=Decimal("40.00"),
    )

    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=amount_result,
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.95,
    )

    assert result.is_valid is True
    assert result.status == "review_required"
    assert "transaction_amount_mismatch" in result.warnings


def test_duplicate_warnings_are_removed() -> None:
    result = normalize_transaction_warnings(
        [
            "transaction_date_year_missing",
            "transaction_date_year_missing",
            "transaction_currency_missing",
        ]
    )

    assert result == [
        "transaction_date_year_missing",
        "transaction_currency_missing",
    ]


def test_blank_warnings_are_removed() -> None:
    result = normalize_transaction_warnings(
        [
            "",
            "   ",
            "transaction_currency_missing",
        ]
    )

    assert result == [
        "transaction_currency_missing"
    ]


def test_validation_result_serializes() -> None:
    result = validate_normalized_transaction(
        date_result=valid_date(),
        description_result=valid_description(),
        amount_result=valid_debit_amount(),
        balance_result=valid_balance(),
        currency="USD",
        source_confidence=0.95,
    ).as_dict()

    assert result == {
        "is_valid": True,
        "needs_review": False,
        "status": "valid",
        "warnings": [],
    }


def test_confidence_calculation_with_balance() -> None:
    confidence = calculate_transaction_confidence(
        source_confidence=0.90,
        date_confidence=0.80,
        description_confidence=0.85,
        amount_confidence=0.95,
        balance_confidence=0.90,
    )

    assert confidence == pytest.approx(0.8850)


def test_confidence_calculation_without_balance() -> None:
    confidence = calculate_transaction_confidence(
        source_confidence=0.90,
        date_confidence=0.80,
        description_confidence=0.85,
        amount_confidence=0.95,
        balance_confidence=None,
    )

    assert confidence == pytest.approx(0.8842)


def test_invalid_confidence_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="source_confidence must be between",
    ):
        calculate_transaction_confidence(
            source_confidence=1.20,
            date_confidence=0.80,
            description_confidence=0.85,
            amount_confidence=0.95,
        )


def test_invalid_validation_source_confidence_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="source_confidence must be between",
    ):
        validate_normalized_transaction(
            date_result=valid_date(),
            description_result=valid_description(),
            amount_result=valid_debit_amount(),
            balance_result=valid_balance(),
            currency="USD",
            source_confidence=-0.10,
        )
