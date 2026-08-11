from __future__ import annotations

from experiments.generic_parser.parse_transactions import (
    _assign_words,
    _clean_amount,
    _column_boundaries,
    _is_date,
    _join_words,
    detect_transaction_header,
    reconstruct_lines,
)
from experiments.ocr.extract_scanned_pdf import extract_scanned_pdf


def main() -> None:
    result = extract_scanned_pdf(
        r"private_data\statements\test_statement.pdf",
        currency="PKR",
    )

    pages = list(result.normalized_pages)
    lines = reconstruct_lines(pages)
    header = detect_transaction_header(lines)

    if header is None:
        print("Transaction header was not found.")
        return

    boundaries = _column_boundaries(header["columns"])

    print("=== ORIGINAL HEADER BOUNDARIES ===")

    for name, left, right in boundaries:
        print(
            name,
            "left:",
            round(left, 2) if left != float("-inf") else "-infinity",
            "right:",
            round(right, 2) if right != float("inf") else "infinity",
        )

    print()
    print("=== PAGE 2 DATE ROWS ===")

    page_2_date_rows = 0

    for index, line in enumerate(lines):
        if line["page_number"] != 2:
            continue

        assigned = _assign_words(line, boundaries)

        values = {
            name: _join_words(words)
            for name, words in assigned.items()
        }

        date_value = values.get("date")

        if not _is_date(date_value):
            continue

        page_2_date_rows += 1

        debit = _clean_amount(values.get("debit"))
        credit = _clean_amount(values.get("credit"))
        amount = _clean_amount(values.get("amount"))
        balance = _clean_amount(values.get("balance"))

        print()
        print("Line index:", index)
        print("Original:", line["text"])
        print("Assigned:", values)
        print("Clean debit:", debit)
        print("Clean credit:", credit)
        print("Clean amount:", amount)
        print("Clean balance:", balance)

        print("Words and centers:")

        for word in line["words"]:
            box = word["bounding_box"]
            center = (box["x0"] + box["x1"]) / 2

            print(
                " ",
                repr(word["text"]),
                "center:",
                round(center, 2),
                "x0:",
                round(box["x0"], 2),
                "x1:",
                round(box["x1"], 2),
            )

        print("-" * 75)

    print()
    print("Page 2 date rows:", page_2_date_rows)


if __name__ == "__main__":
    main()