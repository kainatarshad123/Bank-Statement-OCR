from decimal import Decimal
from pathlib import Path

from experiments.pipeline.process_statement_auto import (
    process_statement_auto,
)


PDF_PATH = Path(
    "validation_pdfs/urdu/native/urdu_mixed_long_statement.pdf"
)


def test_urdu_mixed_native_benchmark() -> None:
    result, routing = process_statement_auto(
        PDF_PATH,
        currency="PKR",
        date_order="DMY",
    )

    payload = result.as_dict()
    metadata = payload["metadata"]
    reconciliation = payload["reconciliation"]

    assert routing.route == "native_text"

    assert payload["transaction_count"] == 40
    assert payload["is_reconciled"] is True

    assert metadata["bank_name"]["value"] == (
        "Crescent Test Bank Pakistan"
    )
    assert metadata["country_code"]["value"] == "PK"
    assert metadata["currency"]["value"] == "PKR"

    assert metadata["languages"] == [
        "Urdu",
        "English",
    ]

    assert metadata["statement_start_date"]["value"] == (
        "2026-07-01"
    )
    assert metadata["statement_end_date"]["value"] == (
        "2026-07-31"
    )

    assert Decimal(
        metadata["opening_balance"]["value"]
    ) == Decimal("845000.00")

    assert Decimal(
        metadata["closing_balance"]["value"]
    ) == Decimal("533100.00")

    assert metadata["bank_name"]["source"][
        "extraction_method"
    ] == "native_text"

    assert metadata["opening_balance"]["source"][
        "extraction_method"
    ] == "native_text"

    assert metadata["closing_balance"]["source"][
        "extraction_method"
    ] == "native_text"

    assert Decimal(
        reconciliation["calculated_closing_balance"]
    ) == Decimal("533100.00")

    assert Decimal(
        reconciliation["balance_difference"]
    ) == Decimal("0.00")