from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None


PARSER_ID = "native_pdf_baseline"
PARSER_VERSION = "0.3.0"
MIN_NATIVE_WORDS = 10
MIN_TEXT_COVERAGE_RATIO = 0.0005


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def compute_sha256(path: Path) -> str:
    hash_obj = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8192), b""):
            hash_obj.update(chunk)
    return hash_obj.hexdigest()


def _require_pymupdf() -> None:
    if fitz is None:
        raise ImportError(
            "PyMuPDF is required for native PDF extraction. "
            "Install dependencies with: pip install -r requirements.txt"
        )


def _bbox_dict(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    page_width: float,
    page_height: float,
) -> dict[str, float | str]:
    return {
        "x0": round(x0, 3),
        "y0": round(y0, 3),
        "x1": round(x1, 3),
        "y1": round(y1, 3),
        "page_width": round(page_width, 3),
        "page_height": round(page_height, 3),
        "coordinate_origin": "top_left",
    }


def inspect_pdf(path: Path) -> dict[str, Any]:
    """Inspect a PDF and preserve page text plus word-level source coordinates."""
    _require_pymupdf()

    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError("Native PDF extraction only accepts .pdf files.")

    document = fitz.open(path)
    try:
        is_password_protected = bool(document.needs_pass)
        if is_password_protected:
            return {
                "page_count": document.page_count,
                "is_password_protected": True,
                "pages": [],
                "native_text_available": False,
                "ocr_required": True,
                "ocr_reason": "password_protected",
            }

        pages: list[dict[str, Any]] = []
        document_word_count = 0

        for page_index in range(document.page_count):
            page = document.load_page(page_index)
            page_width = float(page.rect.width)
            page_height = float(page.rect.height)
            page_area = max(page_width * page_height, 1.0)
            text = page.get_text("text").strip()
            raw_words = page.get_text("words", sort=True)

            words: list[dict[str, Any]] = []
            covered_area = 0.0
            for raw_word in raw_words:
                x0, y0, x1, y1, word_text, block_no, line_no, word_no = raw_word[:8]
                cleaned_text = str(word_text).strip()
                if not cleaned_text:
                    continue
                covered_area += max(float(x1) - float(x0), 0.0) * max(
                    float(y1) - float(y0), 0.0
                )
                words.append(
                    {
                        "text": cleaned_text,
                        "page_number": page_index + 1,
                        "block_number": int(block_no),
                        "line_number": int(line_no),
                        "word_number": int(word_no),
                        "bounding_box": _bbox_dict(
                            float(x0),
                            float(y0),
                            float(x1),
                            float(y1),
                            page_width,
                            page_height,
                        ),
                    }
                )

            word_count = len(words)
            document_word_count += word_count
            text_coverage_ratio = min(covered_area / page_area, 1.0)
            native_text_available = (
                word_count >= MIN_NATIVE_WORDS
                and text_coverage_ratio >= MIN_TEXT_COVERAGE_RATIO
            )

            pages.append(
                {
                    "page_number": page_index + 1,
                    "width": round(page_width, 3),
                    "height": round(page_height, 3),
                    "rotation": int(page.rotation),
                    "text": text,
                    "character_count": len(text),
                    "word_count": word_count,
                    "text_coverage_ratio": round(text_coverage_ratio, 6),
                    "native_text_available": native_text_available,
                    "ocr_required": not native_text_available,
                    "words": words,
                }
            )

        native_pages = sum(1 for page in pages if page["native_text_available"])
        ocr_pages = len(pages) - native_pages
        return {
            "page_count": document.page_count,
            "is_password_protected": False,
            "pages": pages,
            "document_word_count": document_word_count,
            "native_text_pages": native_pages,
            "ocr_candidate_pages": ocr_pages,
            "native_text_available": native_pages > 0,
            "ocr_required": ocr_pages > 0,
            "ocr_reason": "insufficient_native_text" if ocr_pages > 0 else None,
        }
    finally:
        document.close()


def build_document_metadata(
    path: Path,
    inspection: dict[str, Any],
    tenant_id: str = "tenant_01",
    processing_started_at: str | None = None,
) -> dict[str, Any]:
    started_at = processing_started_at or utc_now_iso()
    return {
        "document_id": f"doc_{uuid.uuid4().hex}",
        "tenant_id": tenant_id,
        "original_filename": path.name,
        "file_type": "application/pdf",
        "file_size_bytes": path.stat().st_size,
        "file_hash_sha256": compute_sha256(path),
        "page_count": inspection["page_count"],
        "document_type": "bank_statement",
        "document_status": (
            "password_required"
            if inspection["is_password_protected"]
            else "native_text_inspected"
        ),
        "is_password_protected": inspection["is_password_protected"],
        "processing_started_at": started_at,
        "processing_completed_at": utc_now_iso(),
    }


def build_statement_metadata(
    document_id: str,
    account_id: str | None = None,
    parser_id: str = PARSER_ID,
    parser_version: str = PARSER_VERSION,
) -> dict[str, Any]:
    return {
        "statement_id": f"stmt_{uuid.uuid4().hex}",
        "document_id": document_id,
        "bank_id": None,
        "bank_name": None,
        "country_code": None,
        "languages": [],
        "currency": None,
        "account_id": account_id or f"acct_{uuid.uuid4().hex}",
        "masked_account_number": None,
        "account_holder_name": None,
        "account_type": None,
        "statement_start_date": None,
        "statement_end_date": None,
        "opening_balance": None,
        "closing_balance": None,
        "layout_id": None,
        "parser_id": parser_id,
        "parser_version": parser_version,
        "review_status": "pending",
    }


def _normalize_decimal(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.replace(",", "").strip()
    try:
        return f"{Decimal(cleaned):.2f}"
    except InvalidOperation as exc:
        raise ValueError(f"Invalid financial amount: {value!r}") from exc


def build_transaction(
    document_id: str,
    statement_id: str,
    account_id: str,
    sequence_number: int,
    raw_description: str,
    debit: str | None,
    credit: str | None,
    running_balance: str | None,
    transaction_date: str | None = None,
    currency: str | None = None,
    page_number: int = 1,
    source_bounding_box: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized_debit = _normalize_decimal(debit)
    normalized_credit = _normalize_decimal(credit)
    normalized_balance = _normalize_decimal(running_balance)
    if normalized_debit is not None and normalized_credit is not None:
        raise ValueError("A transaction cannot contain both debit and credit values.")

    signed_amount = None
    if normalized_debit is not None:
        signed_amount = f"{-Decimal(normalized_debit):.2f}"
    elif normalized_credit is not None:
        signed_amount = f"{Decimal(normalized_credit):.2f}"

    now = utc_now_iso()
    return {
        "transaction_id": f"txn_{uuid.uuid4().hex}",
        "document_id": document_id,
        "statement_id": statement_id,
        "account_id": account_id,
        "sequence_number": sequence_number,
        "transaction_date": transaction_date,
        "posting_date": None,
        "value_date": None,
        "raw_description": raw_description,
        "cleaned_description": raw_description.strip(),
        "raw_debit": debit,
        "raw_credit": credit,
        "raw_amount": None,
        "raw_balance": running_balance,
        "debit": normalized_debit,
        "credit": normalized_credit,
        "signed_amount": signed_amount,
        "running_balance": normalized_balance,
        "currency": currency,
        "page_number": page_number,
        "source_bounding_box": source_bounding_box,
        "field_sources": {},
        "extraction_method": "native_text",
        "parser_id": PARSER_ID,
        "parser_version": PARSER_VERSION,
        "field_confidence": {},
        "row_confidence": 0.0,
        "reconciliation_status": "unknown",
        "duplicate_status": "not_evaluated",
        "review_status": "pending",
        "correction_status": "not_corrected",
        "created_at": now,
        "updated_at": now,
    }


def extract_native_pdf(path: Path, tenant_id: str = "tenant_01") -> dict[str, Any]:
    """Inspect native PDF evidence and parse simple coordinate-aligned transactions."""
    started_at = utc_now_iso()
    inspection = inspect_pdf(path)
    document = build_document_metadata(
        path,
        inspection=inspection,
        tenant_id=tenant_id,
        processing_started_at=started_at,
    )
    statement = build_statement_metadata(document_id=document["document_id"])

    from experiments.generic_parser.parse_transactions import parse_native_transactions

    parsed = parse_native_transactions(
        inspection["pages"],
        build_transaction,
        document_id=document["document_id"],
        statement_id=statement["statement_id"],
        account_id=statement["account_id"],
        currency=statement["currency"],
    )

    return {
        "document": document,
        "statement": statement,
        "extraction_summary": {
            "parser_id": PARSER_ID,
            "parser_version": PARSER_VERSION,
            "native_text_available": inspection["native_text_available"],
            "native_text_pages": inspection.get("native_text_pages", 0),
            "ocr_candidate_pages": inspection.get("ocr_candidate_pages", 0),
            "ocr_required": inspection["ocr_required"],
            "ocr_reason": inspection["ocr_reason"],
            "document_word_count": inspection.get("document_word_count", 0),
            "transaction_header_found": parsed["header"] is not None,
            "transaction_count": len(parsed["transactions"]),
            "parser_warnings": parsed["warnings"],
        },
        "pages": inspection["pages"],
        "reconstructed_lines": parsed["lines"],
        "transaction_header": parsed["header"],
        "transaction_headers": parsed["headers"],
        "transactions": parsed["transactions"],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect native PDF text and coordinates using the canonical schema."
    )
    parser.add_argument("pdf_path", help="Path to the input PDF file.")
    parser.add_argument("--tenant-id", default="tenant_01", help="Tenant identifier.")
    parser.add_argument("--output", help="Optional JSON output path. Defaults to stdout.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    path = Path(args.pdf_path)
    result = extract_native_pdf(path, tenant_id=args.tenant_id)
    payload = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
        print(f"Saved native PDF inspection to {args.output}")
    else:
        print(payload)


if __name__ == "__main__":
    main()
