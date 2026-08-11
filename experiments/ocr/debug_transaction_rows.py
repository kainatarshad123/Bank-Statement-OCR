from __future__ import annotations

from experiments.generic_parser.parse_transactions import (
    _assign_words,
    _column_boundaries,
    _join_words,
    _is_date,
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

    print("=== HEADER ===")
    print("Line index:", header["line_index"])
    print("Text:", header["text"])
    print()

    print("=== FIRST LINES AFTER HEADER ===")

    start_index = header["line_index"] + 1
    end_index = min(start_index + 25, len(lines))

    for index in range(start_index, end_index):
        line = lines[index]
        assigned = _assign_words(line, boundaries)

        values = {
            name: _join_words(words)
            for name, words in assigned.items()
        }

        print(f"Line {index}")
        print("Page:", line["page_number"])
        print("Original:", line["text"])
        print("Assigned:", values)
        print("Recognized date:", _is_date(values.get("date")))
        print("-" * 70)


if __name__ == "__main__":
    main()