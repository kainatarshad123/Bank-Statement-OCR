from pathlib import Path

import fitz

from experiments.generic_parser.parse_transactions import (
    detect_transaction_header,
    reconstruct_lines,
)
from experiments.native_pdf.extract_native_pdf import extract_native_pdf, inspect_pdf


def create_aligned_statement_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((55, 55), "Example Bank Statement", fontsize=14)

    x_date, x_desc, x_debit, x_credit, x_balance = 55, 145, 330, 405, 495
    y = 100
    for x, text in [
        (x_date, "Date"),
        (x_desc, "Description"),
        (x_debit, "Debit"),
        (x_credit, "Credit"),
        (x_balance, "Balance"),
    ]:
        page.insert_text((x, y), text, fontsize=9)

    rows = [
        ("2026-01-05", "ATM Withdrawal", "2500.00", "", "7500.00"),
        ("", "Main Boulevard ATM", "", "", ""),
        ("2026-01-06", "Salary", "", "10000.00", "17500.00"),
    ]
    for row_index, row in enumerate(rows, start=1):
        row_y = y + row_index * 24
        for x, value in zip((x_date, x_desc, x_debit, x_credit, x_balance), row):
            if value:
                page.insert_text((x, row_y), value, fontsize=9)

    document.save(path)
    document.close()


def test_reconstruct_lines_and_detect_header(tmp_path: Path) -> None:
    path = tmp_path / "statement.pdf"
    create_aligned_statement_pdf(path)
    inspection = inspect_pdf(path)

    lines = reconstruct_lines(inspection["pages"])
    header = detect_transaction_header(lines)

    assert len(lines) >= 5
    assert header is not None
    assert {column["name"] for column in header["columns"]} == {
        "date",
        "description",
        "debit",
        "credit",
        "balance",
    }


def test_extract_native_pdf_parses_transactions_and_merges_description(tmp_path: Path) -> None:
    path = tmp_path / "statement.pdf"
    create_aligned_statement_pdf(path)

    result = extract_native_pdf(path, tenant_id="tenant_test")

    assert result["extraction_summary"]["transaction_header_found"] is True
    assert result["extraction_summary"]["transaction_count"] == 2
    assert len(result["transactions"]) == 2

    withdrawal = result["transactions"][0]
    salary = result["transactions"][1]

    assert withdrawal["transaction_date"] == "2026-01-05"
    assert withdrawal["debit"] == "2500.00"
    assert withdrawal["signed_amount"] == "-2500.00"
    assert withdrawal["running_balance"] == "7500.00"
    assert "Main Boulevard ATM" in withdrawal["raw_description"]
    assert withdrawal["source_bounding_box"]["coordinate_origin"] == "top_left"

    assert salary["credit"] == "10000.00"
    assert salary["signed_amount"] == "10000.00"
    assert salary["running_balance"] == "17500.00"

def test_short_statement_dates_are_recognized() -> None:
    from experiments.generic_parser.parse_transactions import _is_date

    assert _is_date("10/02") is True
    assert _is_date("1/5") is True
    assert _is_date("10-02") is True

    assert _is_date("10/02/2026") is True
    assert _is_date("2026-10-02") is True

    assert _is_date("POS PURCHASE") is False
    assert _is_date("") is False
    assert _is_date(None) is False


    

def test_amount_column_uses_rightmost_valid_amount() -> None:
    from experiments.generic_parser.parse_transactions import (
        _split_amount_column,
    )

    words = [
        {
            "text": "509499853A",
            "bounding_box": {"x0": 300.0},
        },
        {
            "text": "SSA",
            "bounding_box": {"x0": 340.0},
        },
        {
            "text": "763.01",
            "bounding_box": {"x0": 510.0},
        },
    ]

    spillover, amount = _split_amount_column(words)

    assert spillover == "509499853A SSA"
    assert amount == "763.01"

def test_financial_tokens_merge_french_thousands_spacing() -> None:
    from experiments.generic_parser.parse_transactions import (
        _financial_tokens_from_line,
    )

    line = {
        "words": [
            {
                "text": "27/11/2022",
                "bounding_box": {
                    "x0": 148.449,
                    "x1": 200.572,
                },
            },
            {
                "text": "Paie",
                "bounding_box": {
                    "x0": 218.009,
                    "x1": 239.161,
                },
            },
            {
                "text": "1",
                "bounding_box": {
                    "x0": 404.499,
                    "x1": 410.394,
                },
            },
            {
                "text": "759,00",
                "bounding_box": {
                    "x0": 413.321,
                    "x1": 445.595,
                },
            },
        ]
    }

    tokens = _financial_tokens_from_line(
        line,
        minimum_x=300.0,
    )

    assert tokens == [
        (
            (404.499 + 445.595) / 2,
            "1759.00",
        )
    ]