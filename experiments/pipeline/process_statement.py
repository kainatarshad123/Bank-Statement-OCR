from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from experiments.metadata.extract_statement_metadata import (
    extract_statement_metadata,
)
from experiments.ocr.extract_scanned_pdf import (
    SUPPORTED_IMAGE_SUFFIXES,
    extract_scanned_pdf,
    extract_statement_image,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)
from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


SUPPORTED_STATEMENT_SUFFIXES = frozenset(
    {".pdf", *SUPPORTED_IMAGE_SUFFIXES}
)


def _serialize(value: Any) -> dict[str, Any]:
    """
    Convert supported result objects into dictionaries.

    Pipeline components currently expose ``as_dict`` methods. Mapping support
    is retained for stored JSON results and deterministic tests.
    """

    if isinstance(value, Mapping):
        return dict(value)

    as_dict = getattr(value, "as_dict", None)

    if callable(as_dict):
        serialized = as_dict()

        if not isinstance(serialized, dict):
            raise TypeError(
                "as_dict() must return a dictionary."
            )

        return serialized

    raise TypeError(
        "Expected a mapping or an object with as_dict()."
    )


def _extract_parser_transactions(
    parser_result: Any,
) -> list[dict[str, Any]]:
    """
    Obtain parser transactions from either an object or serialized mapping.
    """

    if isinstance(parser_result, Mapping):
        transactions = parser_result.get("transactions")
    else:
        transactions = getattr(
            parser_result,
            "transactions",
            None,
        )

        if transactions is None:
            as_dict = getattr(
                parser_result,
                "as_dict",
                None,
            )

            if callable(as_dict):
                transactions = as_dict().get(
                    "transactions"
                )

    if not isinstance(
        transactions,
        (list, tuple),
    ):
        raise ValueError(
            "Parser result must contain a transactions list."
        )

    normalized: list[dict[str, Any]] = []

    for transaction in transactions:
        if isinstance(transaction, Mapping):
            normalized.append(dict(transaction))
            continue

        transaction_as_dict = getattr(
            transaction,
            "as_dict",
            None,
        )

        if callable(transaction_as_dict):
            serialized = transaction_as_dict()

            if not isinstance(serialized, dict):
                raise TypeError(
                    "Transaction as_dict() must return a dictionary."
                )

            normalized.append(serialized)
            continue

        raise TypeError(
            "Each parser transaction must be a mapping "
            "or expose as_dict()."
        )

    return normalized


def _collect_warnings(
    metadata: dict[str, Any],
    reconciliation_result: dict[str, Any],
) -> list[str]:
    warnings: list[str] = []

    warning_groups = [
        metadata.get("metadata_warnings", []),
        metadata.get("balance_warnings", []),
        reconciliation_result.get("warnings", []),
    ]

    for group in warning_groups:
        if not isinstance(group, list):
            continue

        for warning in group:
            warning_text = str(warning)

            if warning_text not in warnings:
                warnings.append(warning_text)

    return warnings


def _determine_processing_status(
    metadata: dict[str, Any],
    reconciliation_result: dict[str, Any],
    warnings: list[str],
) -> str:
    """Determine the final statement processing status."""

    reconciliation = reconciliation_result[
        "reconciliation"
    ]

    if reconciliation.get("status") != "reconciled":
        return "review_required"

    if metadata.get("review_status") == "review_required":
        return "review_required"

    transactions = reconciliation_result.get(
        "transactions",
        [],
    )

    for transaction in transactions:
        if not isinstance(transaction, dict):
            continue

        if transaction.get("status") in {
            "review_required",
            "invalid",
        }:
            return "review_required"

    if warnings:
        return "review_required"

    return "completed"

def determine_processing_status(
    metadata: dict[str, Any],
    reconciliation_result: dict[str, Any],
    warnings: list[str],
) -> str:
    """Return the canonical final processing status."""

    return _determine_processing_status(
        metadata,
        reconciliation_result,
        warnings,
    )

def process_scanned_statement(
    pdf_path: str | Path,
    *,
    page_numbers: list[int] | None = None,
    dpi: int = 300,
    language: str = "eng",
    page_segmentation_mode: int = 6,
    minimum_ocr_confidence: float = 0.20,
    currency: str | None = None,
    document_id: str | None = None,
    statement_id: str | None = None,
    account_id: str | None = None,
    statement_year: int | None = None,
    date_order: str = "MDY",
    pipeline_version: str = "0.2.0",
) -> FinalStatementResult:
    """
    Process one OCR-based bank statement into the canonical final result.

    Supported inputs:

        - scanned PDF
        - PNG
        - JPG / JPEG
        - TIFF / TIF

    Workflow:

        scanned PDF or statement image
        -> page rendering/loading and OCR
        -> OCR line reconstruction
        -> generic transaction parsing
        -> statement metadata extraction
        -> ledger/detail consolidation
        -> transaction normalization
        -> totals and running-balance reconciliation
        -> FinalStatementResult

    ``page_numbers`` applies only to PDF inputs. Multi-frame TIFF files are
    treated as multi-page image statements and all frames are processed.
    """

    path = Path(pdf_path).expanduser().resolve()

    if not path.exists():
        if path.suffix.lower() == ".pdf":
            raise FileNotFoundError(
                f"Statement PDF not found: {path}"
            )

        raise FileNotFoundError(
            f"Statement input not found: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Statement input is not a file: {path}"
        )

    suffix = path.suffix.lower()

    if suffix not in SUPPORTED_STATEMENT_SUFFIXES:
        supported_images = ", ".join(
            sorted(SUPPORTED_IMAGE_SUFFIXES)
        )
        raise ValueError(
            "The statement input must be a PDF or supported image file "
            f"({supported_images}). "
            f"Received: {suffix or '<none>'}."
        )

    if suffix == ".pdf":
        extraction = extract_scanned_pdf(
            path,
            page_numbers=page_numbers,
            dpi=dpi,
            language=language,
            page_segmentation_mode=page_segmentation_mode,
            minimum_ocr_confidence=minimum_ocr_confidence,
            currency=currency,
            document_id=document_id,
            statement_id=statement_id,
            account_id=account_id,
        )
    else:
        if page_numbers is not None:
            raise ValueError(
                "page_numbers is supported only for PDF inputs. "
                "Image inputs process all available image frames."
            )

        extraction = extract_statement_image(
            path,
            dpi=dpi,
            language=language,
            page_segmentation_mode=page_segmentation_mode,
            minimum_ocr_confidence=minimum_ocr_confidence,
            currency=currency,
            document_id=document_id,
            statement_id=statement_id,
            account_id=account_id,
        )

    lines = list(extraction.lines)

    if not lines:
        raise ValueError(
            "OCR extraction produced no reconstructed lines."
        )

    metadata_result = extract_statement_metadata(
        lines
    )
    metadata = _serialize(metadata_result)

    transactions = _extract_parser_transactions(
        extraction.parser_result
    )

    reconciliation_result = reconcile_statement(
        transactions,
        metadata,
        statement_year=statement_year,
        date_order=date_order,
        extraction_method="ocr",
    )

    warnings = _collect_warnings(
        metadata,
        reconciliation_result,
    )

    processing_status = _determine_processing_status(
        metadata,
        reconciliation_result,
        warnings,
    )

    document = DocumentInformation(
        document_id=str(extraction.document_id),
        statement_id=str(extraction.statement_id),
        account_id=str(extraction.account_id),
        source_path=str(extraction.source_path),
        page_count=int(extraction.page_count),
        extraction_method="ocr",
    )

    return FinalStatementResult(
        document=document,
        metadata=metadata,
        transactions=reconciliation_result[
            "transactions"
        ],
        consolidation=reconciliation_result[
            "consolidation"
        ],
        reconciliation=reconciliation_result[
            "reconciliation"
        ],
        processing_status=processing_status,
        warnings=warnings,
        pipeline_version=pipeline_version,
    )