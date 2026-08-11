from __future__ import annotations

from experiments.generic_parser.parse_transactions import (
    _assign_words,
    _clean_amount,
    _column_boundaries,
    _header_from_line,
    _is_date,
    _join_words,
    _section_amount_side,
    reconstruct_lines,
)
from experiments.ocr.extract_scanned_pdf import extract_scanned_pdf


def main() -> None:
    result = extract_scanned_pdf(
        r"private_data\statements\test_statement.pdf",
        currency="PKR",
    )

    lines = reconstruct_lines(list(result.normalized_pages))

    current_boundaries: list[tuple[str, float, float]] | None = None
    active_section: str | None = None
    missing_count = 0

    for index, line in enumerate(lines):
        section = _section_amount_side(line["text"])

        if section is not None:
            active_section = section
            print()
            print("SECTION:", line["text"])
            print("Amount side:", active_section)
            continue

        header = _header_from_line(line, index)

        if header is not None:
            current_boundaries = _column_boundaries(header["columns"])

            print()
            print("HEADER:", header["text"])
            print("Page:", header["page_number"])
            print("Boundaries:", current_boundaries)
            continue

        if current_boundaries is None:
            continue

        assigned = _assign_words(line, current_boundaries)

        values = {
            name: _join_words(words)
            for name, words in assigned.items()
        }

        if not _is_date(values.get("date")):
            continue

        debit = _clean_amount(values.get("debit"))
        credit = _clean_amount(values.get("credit"))
        amount = _clean_amount(values.get("amount"))

        if debit is not None or credit is not None or amount is not None:
            continue

        missing_count += 1

        print()
        print("=" * 75)
        print("MISSING AMOUNT ROW:", missing_count)
        print("Line index:", index)
        print("Page:", line["page_number"])
        print("Section:", active_section)
        print("Original:", line["text"])
        print("Assigned:", values)
        print("Words and centers:")

        for word in line["words"]:
            box = word["bounding_box"]
            center = (box["x0"] + box["x1"]) / 2

            print(
                repr(word["text"]),
                "center:",
                round(center, 2),
                "confidence:",
                word.get("ocr_confidence"),
            )

        # Show neighboring lines because OCR may place the amount separately.
        print("Previous line:")

        if index > 0:
            print(lines[index - 1]["text"])
        else:
            print("None")

        print("Next line:")

        if index + 1 < len(lines):
            print(lines[index + 1]["text"])
        else:
            print("None")

    print()
    print("Total missing-amount rows:", missing_count)


if __name__ == "__main__":
    main()