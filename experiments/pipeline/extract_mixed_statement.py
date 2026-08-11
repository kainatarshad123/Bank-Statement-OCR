from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import uuid

from experiments.generic_parser.parse_transactions import (
    parse_native_transactions,
    reconstruct_lines,
)
from experiments.native_pdf.extract_native_pdf import (
    build_transaction,
    inspect_pdf,
)
from experiments.ocr.extract_scanned_pdf import (
    extract_scanned_pdf,
)


@dataclass(frozen=True)
class MixedStatementExtractionResult:
    document_id: str
    statement_id: str
    account_id: str
    source_path: str
    page_count: int
    native_page_numbers: tuple[int, ...]
    ocr_page_numbers: tuple[int, ...]
    pages: tuple[dict[str, Any], ...]
    lines: tuple[dict[str, Any], ...]
    parser_result: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "statement_id": self.statement_id,
            "account_id": self.account_id,
            "source_path": self.source_path,
            "page_count": self.page_count,
            "native_page_numbers": list(
                self.native_page_numbers
            ),
            "ocr_page_numbers": list(
                self.ocr_page_numbers
            ),
            "pages": list(self.pages),
            "lines": list(self.lines),
            "parser_result": self.parser_result,
        }


def _normalize_native_page(
    page: dict[str, Any],
) -> dict[str, Any]:
    normalized = dict(page)
    normalized["extraction_method"] = "native_text"
    normalized["native_text_available"] = True
    normalized["ocr_required"] = False
    return normalized


def merge_extracted_pages(
    native_pages: list[dict[str, Any]],
    ocr_pages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    combined = [
        _normalize_native_page(page)
        for page in native_pages
    ] + [
        dict(page)
        for page in ocr_pages
    ]

    page_numbers = [
        int(page["page_number"])
        for page in combined
    ]

    if len(page_numbers) != len(set(page_numbers)):
        raise ValueError(
            "Duplicate page numbers were produced during mixed extraction."
        )

    return sorted(
        combined,
        key=lambda page: int(page["page_number"]),
    )


def extract_mixed_statement(
    pdf_path: str | Path,
    *,
    dpi: int = 300,
    language: str = "eng",
    page_segmentation_mode: int = 6,
    minimum_ocr_confidence: float = 0.20,
    currency: str | None = None,
    document_id: str | None = None,
    statement_id: str | None = None,
    account_id: str | None = None,
) -> MixedStatementExtractionResult:
    path = Path(pdf_path).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(
            f"Statement PDF not found: {path}"
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError(
            "The statement input must be a PDF file."
        )

    inspection = inspect_pdf(path)
    inspected_pages = inspection["pages"]

    native_pages = [
        page
        for page in inspected_pages
        if bool(page.get("native_text_available"))
        and not bool(page.get("ocr_required"))
    ]

    ocr_page_numbers = [
        int(page["page_number"])
        for page in inspected_pages
        if bool(page.get("ocr_required"))
    ]

    resolved_document_id = (
        document_id or f"doc_{uuid.uuid4().hex}"
    )
    resolved_statement_id = (
        statement_id or f"stmt_{uuid.uuid4().hex}"
    )
    resolved_account_id = (
        account_id or f"acct_{uuid.uuid4().hex}"
    )

    ocr_pages: list[dict[str, Any]] = []

    if ocr_page_numbers:
        ocr_result = extract_scanned_pdf(
            path,
            page_numbers=ocr_page_numbers,
            dpi=dpi,
            language=language,
            page_segmentation_mode=page_segmentation_mode,
            minimum_ocr_confidence=minimum_ocr_confidence,
            currency=currency,
            document_id=resolved_document_id,
            statement_id=resolved_statement_id,
            account_id=resolved_account_id,
        )

        ocr_pages = [
            dict(page)
            for page in ocr_result.normalized_pages
        ]

    merged_pages = merge_extracted_pages(
        native_pages,
        ocr_pages,
    )

    lines = reconstruct_lines(
        merged_pages,
        y_tolerance=4.0,
    )

    parser_result = parse_native_transactions(
        merged_pages,
        build_transaction,
        document_id=resolved_document_id,
        statement_id=resolved_statement_id,
        account_id=resolved_account_id,
        currency=currency,
    )

    return MixedStatementExtractionResult(
        document_id=resolved_document_id,
        statement_id=resolved_statement_id,
        account_id=resolved_account_id,
        source_path=str(path),
        page_count=len(merged_pages),
        native_page_numbers=tuple(
            int(page["page_number"])
            for page in native_pages
        ),
        ocr_page_numbers=tuple(ocr_page_numbers),
        pages=tuple(merged_pages),
        lines=tuple(lines),
        parser_result=parser_result,
    )