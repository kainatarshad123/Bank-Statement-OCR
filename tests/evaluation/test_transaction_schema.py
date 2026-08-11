from __future__ import annotations

from decimal import Decimal

import pytest

from experiments.transactions.transaction_schema import (
    NormalizedTransaction,
    TransactionSource,
)


def build_source() -> TransactionSource:
    return TransactionSource(
        page_number=1,
        bounding_box={
            "x0": 10.0,
            "y0": 20.0,
            "x1": 300.0,
            "y1": 40.0,
            "page_width": 612.0,
            "page_height": 792.0,
            "coordinate_origin": "top_left",
        },
        extraction_method="ocr",
        source_text="10/12 Grocery Store 42.50 527.46",
        confidence=0.94,
    )


def test_valid_debit_transaction() -> None:
    transaction = NormalizedTransaction(
        transaction_index=1,
        transaction_date="2025-10-12",
        description="Grocery Store",
        transaction_type="debit",
        amount=Decimal("42.50"),
        debit=Decimal("42.50"),
        credit=None,
        balance=Decimal("527.46"),
        currency="USD",
        source=build_source(),
        raw_date="10/12",
        raw_description="Grocery Store",
        raw_amount="42.50",
        confidence=0.92,
        status="valid",
        warnings=[],
    )

    assert transaction.transaction_type == "debit"
    assert transaction.debit == Decimal("42.50")
    assert transaction.credit is None


def test_valid_credit_transaction() -> None:
    transaction = NormalizedTransaction(
        transaction_index=2,
        transaction_date="2025-10-15",
        description="Salary Deposit",
        transaction_type="credit",
        amount=Decimal("1200.00"),
        debit=None,
        credit=Decimal("1200.00"),
        balance=Decimal("1727.46"),
        currency="USD",
        source=build_source(),
        confidence=0.96,
        status="valid",
    )

    assert transaction.credit == Decimal("1200.00")
    assert transaction.debit is None


def test_unknown_transaction_type_is_allowed() -> None:
    transaction = NormalizedTransaction(
        transaction_index=3,
        transaction_date=None,
        description="Unclassified Transaction",
        transaction_type="unknown",
        amount=None,
        debit=None,
        credit=None,
        balance=None,
        currency=None,
        source=build_source(),
        confidence=0.50,
        status="review_required",
        warnings=["transaction_type_unknown"],
    )

    assert transaction.transaction_type == "unknown"
    assert transaction.status == "review_required"


def test_transaction_cannot_have_both_debit_and_credit() -> None:
    with pytest.raises(
        ValueError,
        match="cannot contain both debit and credit",
    ):
        NormalizedTransaction(
            transaction_index=1,
            transaction_date="2025-10-12",
            description="Invalid Transaction",
            transaction_type="unknown",
            amount=Decimal("10.00"),
            debit=Decimal("10.00"),
            credit=Decimal("10.00"),
            balance=None,
            currency="USD",
            source=build_source(),
        )


def test_debit_transaction_cannot_contain_credit() -> None:
    with pytest.raises(
        ValueError,
        match="Debit transactions cannot contain a credit value",
    ):
        NormalizedTransaction(
            transaction_index=1,
            transaction_date="2025-10-12",
            description="Invalid Debit",
            transaction_type="debit",
            amount=Decimal("10.00"),
            debit=None,
            credit=Decimal("10.00"),
            balance=None,
            currency="USD",
            source=build_source(),
        )


def test_credit_transaction_cannot_contain_debit() -> None:
    with pytest.raises(
        ValueError,
        match="Credit transactions cannot contain a debit value",
    ):
        NormalizedTransaction(
            transaction_index=1,
            transaction_date="2025-10-12",
            description="Invalid Credit",
            transaction_type="credit",
            amount=Decimal("10.00"),
            debit=Decimal("10.00"),
            credit=None,
            balance=None,
            currency="USD",
            source=build_source(),
        )


def test_transaction_index_must_be_positive() -> None:
    with pytest.raises(
        ValueError,
        match="transaction_index must be at least 1",
    ):
        NormalizedTransaction(
            transaction_index=0,
            transaction_date=None,
            description="Invalid Index",
            transaction_type="unknown",
            amount=None,
            debit=None,
            credit=None,
            balance=None,
            currency=None,
            source=build_source(),
        )


def test_description_cannot_be_empty() -> None:
    with pytest.raises(
        ValueError,
        match="description cannot be empty",
    ):
        NormalizedTransaction(
            transaction_index=1,
            transaction_date=None,
            description="   ",
            transaction_type="unknown",
            amount=None,
            debit=None,
            credit=None,
            balance=None,
            currency=None,
            source=build_source(),
        )


def test_source_requires_complete_coordinates() -> None:
    with pytest.raises(
        ValueError,
        match="bounding box is missing",
    ):
        TransactionSource(
            page_number=1,
            bounding_box={
                "x0": 10.0,
                "y0": 20.0,
            },
            extraction_method="ocr",
            source_text="Test row",
            confidence=0.90,
        )


def test_as_dict_serializes_decimals() -> None:
    transaction = NormalizedTransaction(
        transaction_index=1,
        transaction_date="2025-10-12",
        description="Grocery Store",
        transaction_type="debit",
        amount=Decimal("42.50"),
        debit=Decimal("42.50"),
        credit=None,
        balance=Decimal("527.46"),
        currency="USD",
        source=build_source(),
        confidence=0.92,
        status="valid",
    )

    result = transaction.as_dict()

    assert result["amount"] == "42.50"
    assert result["debit"] == "42.50"
    assert result["credit"] is None
    assert result["balance"] == "527.46"
    assert result["confidence"] == 0.92
