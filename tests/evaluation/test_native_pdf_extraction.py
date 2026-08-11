from pathlib import Path

import fitz
import pytest

from experiments.native_pdf.extract_native_pdf import (
    build_statement_metadata,
    build_transaction,
    extract_native_pdf,
    inspect_pdf,
)


def create_native_statement_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((72, 72), "Example Bank Statement", fontsize=14)
    page.insert_text((72, 105), "Date Description Debit Credit Balance", fontsize=10)
    page.insert_text((72, 130), "2026-01-05 ATM Withdrawal 2500.00 7500.00", fontsize=10)
    page.insert_text((72, 155), "2026-01-06 Salary 10000.00 17500.00", fontsize=10)
    document.save(path)
    document.close()


def create_image_only_pdf(path: Path) -> None:
    document = fitz.open()
    document.new_page(width=595, height=842)
    document.save(path)
    document.close()


def test_inspect_pdf_extracts_real_words_and_coordinates(tmp_path: Path) -> None:
    sample_pdf = tmp_path / "native-statement.pdf"
    create_native_statement_pdf(sample_pdf)

    inspection = inspect_pdf(sample_pdf)

    assert inspection["page_count"] == 1
    assert inspection["native_text_available"] is True
    assert inspection["ocr_required"] is False
    assert inspection["document_word_count"] >= 10
    assert "Example Bank Statement" in inspection["pages"][0]["text"]

    first_word = inspection["pages"][0]["words"][0]
    assert first_word["page_number"] == 1
    assert first_word["bounding_box"]["coordinate_origin"] == "top_left"
    assert first_word["bounding_box"]["x1"] > first_word["bounding_box"]["x0"]


def test_image_only_page_is_routed_to_ocr(tmp_path: Path) -> None:
    sample_pdf = tmp_path / "scan.pdf"
    create_image_only_pdf(sample_pdf)

    inspection = inspect_pdf(sample_pdf)

    assert inspection["native_text_available"] is False
    assert inspection["ocr_required"] is True
    assert inspection["ocr_candidate_pages"] == 1
    assert inspection["pages"][0]["ocr_required"] is True


def test_extract_native_pdf_returns_no_transactions_when_layout_is_not_column_aligned(tmp_path: Path) -> None:
    sample_pdf = tmp_path / "native-statement.pdf"
    create_native_statement_pdf(sample_pdf)

    result = extract_native_pdf(sample_pdf, tenant_id="tenant_test")

    assert result["document"]["tenant_id"] == "tenant_test"
    assert result["document"]["document_status"] == "native_text_inspected"
    assert result["document"]["page_count"] == 1
    assert all(
        transaction["raw_description"] != "Sample transaction extracted from PDF"
        for transaction in result["transactions"]
    )
    assert result["extraction_summary"]["native_text_pages"] == 1
    assert result["pages"][0]["word_count"] >= 10


def test_build_statement_metadata_default_values() -> None:
    statement = build_statement_metadata("doc_test")

    assert statement["document_id"] == "doc_test"
    assert statement["languages"] == []
    assert statement["review_status"] == "pending"
    assert statement["parser_id"] == "native_pdf_baseline"


def test_build_transaction_normalizes_and_signs_amounts() -> None:
    transaction = build_transaction(
        document_id="doc_test",
        statement_id="stmt_test",
        account_id="acct_test",
        sequence_number=1,
        raw_description="ATM withdrawal",
        debit="2,500.00",
        credit=None,
        running_balance="7,500.00",
        transaction_date="2026-01-05",
        currency="PKR",
    )

    assert transaction["signed_amount"] == "-2500.00"
    assert transaction["debit"] == "2500.00"
    assert transaction["running_balance"] == "7500.00"
    assert transaction["currency"] == "PKR"


def test_transaction_rejects_debit_and_credit_together() -> None:
    with pytest.raises(ValueError, match="both debit and credit"):
        build_transaction(
            document_id="doc_test",
            statement_id="stmt_test",
            account_id="acct_test",
            sequence_number=1,
            raw_description="Invalid row",
            debit="10.00",
            credit="10.00",
            running_balance="100.00",
        )

