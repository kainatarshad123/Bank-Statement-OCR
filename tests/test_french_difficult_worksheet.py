from __future__ import annotations

from pathlib import Path

from experiments.pipeline.process_statement_safely import (
    process_statement_safely,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_PATH = (
    PROJECT_ROOT
    / "validation_pdfs"
    / "french"
    / "difficult"
    / "french_difficult_01.pdf"
)


def test_french_worksheet_does_not_create_page_sized_transactions() -> None:
    outcome = process_statement_safely(
        PDF_PATH,
        currency="EUR",
    )

    assert outcome.succeeded is True
    assert outcome.result is not None

    transactions = outcome.result.get("transactions") or []

    for transaction in transactions:
        description = str(
            transaction.get("description") or ""
        )

        assert len(description) < 300, (
            "Parser created an oversized transaction description "
            "from worksheet prose:\n"
            f"{description}"
        )


def test_french_worksheet_does_not_append_summary_rows() -> None:
    outcome = process_statement_safely(
        PDF_PATH,
        currency="EUR",
    )

    assert outcome.succeeded is True
    assert outcome.result is not None

    transactions = outcome.result.get("transactions") or []

    forbidden_markers = (
        "total",
        "solde crÃ©diteur",
        "solde crediteur",
        "solde dÃ©biteur",
        "solde debiteur",
    )

    for transaction in transactions:
        description = str(
            transaction.get("description") or ""
        ).casefold()

        assert not any(
            marker in description
            for marker in forbidden_markers
        ), (
            "Statement summary text was appended to a transaction:\n"
            f"{description}"
        )

def test_french_worksheet_selects_one_complete_statement_copy() -> None:
    outcome = process_statement_safely(
        PDF_PATH,
        currency="EUR",
    )

    assert outcome.succeeded is True
    assert outcome.result is not None

    transactions = outcome.result.get("transactions") or []

    assert len(transactions) == 13

    page_numbers = {
        (transaction.get("source") or {}).get("page_number")
        for transaction in transactions
    }

    assert page_numbers == {2}

def test_french_four_column_table_does_not_invent_balances() -> None:
    outcome = process_statement_safely(
        PDF_PATH,
        currency="EUR",
    )

    assert outcome.succeeded is True
    assert outcome.result is not None

    transactions = outcome.result.get("transactions") or []

    assert len(transactions) == 13
    assert all(
        transaction.get("balance") is None
        for transaction in transactions
    )
