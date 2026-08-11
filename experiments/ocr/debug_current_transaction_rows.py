from __future__ import annotations

import json
from pathlib import Path

from experiments.generic_parser.parse_transactions import (
    _assign_words,
    _clean_amount,
    _column_boundaries,
    _is_date,
    _join_words,
    detect_transaction_header,
    reconstruct_lines,
)
from experiments.ocr.extract_scanned_pdf import (
    extract_scanned_pdf,
)


def main() -> None:
    result_path = Path("ocr_pipeline_result.json")

    payload = json.loads(
        result_path.read_text(encoding="utf-8")
    )

    source_path = payload.get(
        "summary",
        {},
    ).get("source_path")

    if not source_path:
        raise ValueError(
            "summary.source_path is missing from "
            "ocr_pipeline_result.json"
        )

    print("Source PDF:", source_path)

    result = extract_scanned_pdf(
        source_path,
        currency="USD",
    )

    pages = list(result.normalized_pages)
    lines = reconstruct_lines(pages)

    header = detect_transaction_header(lines)

    if header is None:
        print("Transaction header was not found.")
        return

    boundaries = _column_boundaries(
        header["columns"]
    )

    print()
    print("=== HEADER ===")
    print("Line index:", header["line_index"])
    print("Text:", header["text"])
    print("Boundaries:", boundaries)

    print()
    print("=== FIRST 40 LINES AFTER HEADER ===")

    start_index = header["line_index"] + 1
    end_index = min(
        start_index + 40,
        len(lines),
    )

    recognized_dates = 0
    rows_with_amounts = 0

    for index in range(start_index, end_index):
        line = lines[index]
        assigned = _assign_words(
            line,
            boundaries,
        )

        values = {
            name: _join_words(words)
            for name, words in assigned.items()
        }

        date_value = values.get("date")
        is_date = _is_date(date_value)

        debit = _clean_amount(
            values.get("debit")
        )
        credit = _clean_amount(
            values.get("credit")
        )
        balance = _clean_amount(
            values.get("balance")
        )

        if is_date:
            recognized_dates += 1

        if debit or credit:
            rows_with_amounts += 1

        print()
        print(f"Line {index}")
        print("Page:", line["page_number"])
        print("Original:", line["text"])
        print("Assigned:", values)
        print("Recognized date:", is_date)
        print("Parsed debit:", debit)
        print("Parsed credit:", credit)
        print("Parsed balance:", balance)
        print("-" * 70)

    print()
    print("=== DEBUG SUMMARY ===")
    print("Recognized dates:", recognized_dates)
    print("Rows with debit or credit:", rows_with_amounts)
    print(
        "Parser transaction count:",
        len(result.parser_result.get("transactions", [])),
    )
    print(
        "Parser warnings:",
        result.parser_result.get("warnings", []),
    )


if __name__ == "__main__":
    main()