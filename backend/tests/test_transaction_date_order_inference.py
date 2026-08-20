from datetime import date

from experiments.transactions.normalize_transactions import (
    _infer_transaction_date_order,
    normalize_transaction_records,
)


def date_transaction(
    raw_date: str,
) -> dict:
    return {
        "transaction_date": raw_date,
    }


def full_transaction(
    raw_date: str,
    description: str,
    debit: str,
    *,
    page_number: int = 1,
) -> dict:
    return {
        "transaction_date": raw_date,
        "raw_description": description,
        "raw_debit": debit,
        "raw_credit": None,
        "raw_balance": None,
        "page_number": page_number,
        "source_bounding_box": {
            "x0": 10.0,
            "y0": 20.0,
            "x1": 250.0,
            "y1": 40.0,
            "page_width": 595.0,
            "page_height": 842.0,
            "coordinate_origin": "top_left",
        },
        "row_confidence": 0.90,
    }


def test_unambiguous_dmy_evidence_overrides_mdy_default() -> None:
    transactions = [
        date_transaction("05/10/2002"),
        date_transaction("13/10/2022"),
        date_transaction("22/10/2022"),
    ]

    assert (
        _infer_transaction_date_order(
            transactions,
            default="MDY",
        )
        == "DMY"
    )


def test_unambiguous_mdy_evidence_overrides_dmy_default() -> None:
    transactions = [
        date_transaction("10/05/2022"),
        date_transaction("10/13/2022"),
        date_transaction("11/22/2022"),
    ]

    assert (
        _infer_transaction_date_order(
            transactions,
            default="DMY",
        )
        == "MDY"
    )


def test_ambiguous_dates_keep_configured_default() -> None:
    transactions = [
        date_transaction("05/10/2022"),
        date_transaction("01/08/2022"),
    ]

    assert (
        _infer_transaction_date_order(
            transactions,
            default="MDY",
        )
        == "MDY"
    )


def test_conflicting_evidence_keeps_configured_default() -> None:
    transactions = [
        date_transaction("13/10/2022"),
        date_transaction("10/13/2022"),
    ]

    assert (
        _infer_transaction_date_order(
            transactions,
            default="MDY",
        )
        == "MDY"
    )


def test_batch_normalization_applies_document_dmy_order() -> None:
    transactions = [
        full_transaction(
            "05/10/2002",
            "Telecom",
            "34.00",
        ),
        full_transaction(
            "13/10/2022",
            "Energy",
            "93.00",
        ),
    ]

    normalized = normalize_transaction_records(
        transactions,
        currency="EUR",
        statement_start=date(2022, 10, 1),
        statement_end=date(2022, 11, 2),
        date_order="MDY",
        extraction_method="native_text",
    )

    first = normalized[0]

    assert (
        first.transaction_date
        == "2002-10-05"
    )

    assert (
        first.raw_date
        == "05/10/2002"
    )

    assert (
        "transaction_date_outside_statement_period"
        in first.warnings
    )