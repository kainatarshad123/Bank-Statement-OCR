from __future__ import annotations

import json
from pathlib import Path

from experiments.ocr.extract_scanned_pdf import (
    extract_scanned_pdf,
)


def main() -> None:
    source_pdf = Path(
        r"private_data\statements\test_statement.pdf"
    )

    output_path = Path(
        "ocr_pipeline_result.json"
    )

    result = extract_scanned_pdf(
        source_pdf,
        currency="USD",
    )

    payload = {
        "summary": result.summary(),
        "lines": list(result.lines),
        "parser_result": result.parser_result,
    }

    output_path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    transaction_count = len(
        result.parser_result.get(
            "transactions",
            [],
        )
    )

    print("Output:", output_path.resolve())
    print("Transaction count:", transaction_count)
    print(
        "Parser warnings:",
        result.parser_result.get("warnings", []),
    )


if __name__ == "__main__":
    main()