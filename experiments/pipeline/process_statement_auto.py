from __future__ import annotations

from pathlib import Path

from experiments.metadata.extract_statement_metadata import (
    extract_statement_metadata,
)
from experiments.native_pdf.extract_native_pdf import (
    extract_native_pdf,
)
from experiments.pipeline.process_mixed_statement import (
    process_mixed_statement,
)
from experiments.pipeline.process_statement import (
    _collect_warnings,
    _determine_processing_status,
    process_scanned_statement,
)
from experiments.pipeline.route_statement_extraction import (
    ExtractionRoutingDecision,
    route_statement_extraction,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)
from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


MINIMUM_NATIVE_TRANSACTION_COUNT = 1


def _process_native_statement(
    pdf_path: Path,
    *,
    tenant_id: str,
    currency: str | None,
    statement_year: int | None,
    date_order: str,
    pipeline_version: str,
) -> FinalStatementResult:
    """
    Process a statement using embedded PDF text.

    Native extraction is rejected when it cannot produce reconstructed
    text lines or usable transactions. The automatic router can then
    retry the statement with OCR.
    """

    native_result = extract_native_pdf(
        pdf_path,
        tenant_id=tenant_id,
    )

    lines = native_result.get(
        "reconstructed_lines",
        [],
    )

    transactions = native_result.get(
        "transactions",
        [],
    )

    if not isinstance(lines, list) or not lines:
        raise ValueError(
            "Native extraction produced no reconstructed lines."
        )

    if not isinstance(transactions, list):
        raise ValueError(
            "Native extraction transactions must be a list."
        )

    if len(transactions) < MINIMUM_NATIVE_TRANSACTION_COUNT:
        raise ValueError(
            "Native extraction produced no usable transactions."
        )

    # Preserve correct metadata provenance for embedded/native PDF text.
    #
    # Metadata source creation defaults to "ocr" for legacy OCR callers.
    # Native reconstructed lines are explicitly marked here so metadata
    # fields extracted from them report "native_text".
    for line in lines:
        if isinstance(line, dict):
            line["extraction_method"] = "native_text"

    metadata_result = extract_statement_metadata(
        lines,
    )

    metadata = metadata_result.as_dict()

    if currency:
        currency_field = metadata.get("currency")

        if isinstance(currency_field, dict):
            currency_field["value"] = currency
            currency_field["confidence"] = 1.0
            currency_field["source"] = "processing_parameter"
            currency_field["raw_value"] = currency
            currency_field["needs_review"] = False
        else:
            metadata["currency"] = {
                "value": currency,
                "confidence": 1.0,
                "source": "processing_parameter",
                "raw_value": currency,
                "needs_review": False,
            }

    document_payload = native_result["document"]
    statement_payload = native_result["statement"]

    reconciliation_result = reconcile_statement(
        transactions,
        metadata,
        statement_year=statement_year,
        extraction_method="native_text",
        date_order=date_order,
    )

    reconciled_transactions = reconciliation_result.get(
        "transactions",
        [],
    )

    if not isinstance(
        reconciled_transactions,
        list,
    ):
        raise ValueError(
            "Native reconciliation transactions must be a list."
        )

    if (
        len(reconciled_transactions)
        < MINIMUM_NATIVE_TRANSACTION_COUNT
    ):
        raise ValueError(
            "Native reconciliation produced no usable transactions."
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
        document_id=str(
            document_payload["document_id"]
        ),
        statement_id=str(
            statement_payload["statement_id"]
        ),
        account_id=str(
            statement_payload["account_id"]
        ),
        source_path=str(
            document_payload.get(
                "source_path",
                pdf_path,
            )
        ),
        page_count=int(
            document_payload.get(
                "page_count",
                len(
                    native_result.get(
                        "pages",
                        [],
                    )
                ),
            )
        ),
        extraction_method="native_text",
    )

    return FinalStatementResult(
        document=document,
        metadata=metadata,
        transactions=reconciled_transactions,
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


def _process_with_ocr(
    statement_path: Path,
    *,
    currency: str | None,
    statement_year: int | None,
    date_order: str,
    dpi: int,
    language: str,
    page_segmentation_mode: int,
    minimum_ocr_confidence: float,
    pipeline_version: str,
) -> FinalStatementResult:
    """
    Run the complete OCR pipeline for a scanned PDF or statement image.
    """

    return process_scanned_statement(
        statement_path,
        dpi=dpi,
        language=language,
        page_segmentation_mode=page_segmentation_mode,
        minimum_ocr_confidence=minimum_ocr_confidence,
        currency=currency,
        statement_year=statement_year,
        date_order=date_order,
        pipeline_version=pipeline_version,
    )


def _ocr_fallback_decision(
    original: ExtractionRoutingDecision,
) -> ExtractionRoutingDecision:
    """
    Return a routing decision that records a native-to-OCR fallback.
    """

    return ExtractionRoutingDecision(
        route="ocr",
        reason="native_text_extraction_failed_ocr_fallback",
        page_count=original.page_count,
        native_text_pages=original.native_text_pages,
        ocr_candidate_pages=original.page_count,
        document_word_count=original.document_word_count,
    )


def process_statement_auto(
    pdf_path: str | Path,
    *,
    currency: str | None = None,
    statement_year: int | None = None,
    tenant_id: str = "tenant_01",
    dpi: int = 300,
    language: str = "eng",
    date_order: str = "MDY",
    page_segmentation_mode: int = 6,
    minimum_ocr_confidence: float = 0.20,
    pipeline_version: str = "0.5.0",
) -> tuple[
    FinalStatementResult,
    ExtractionRoutingDecision,
]:
    """
    Inspect a statement and run the strongest appropriate pipeline.

    Supported top-level inputs include PDFs and the image formats accepted by
    the shared OCR pipeline.

    Routing behavior:

        native_text
            Try embedded-text extraction first. If native extraction raises
            ValueError because the text cannot produce usable transactions,
            retry the complete document using OCR.

        mixed
            Run the existing page-level mixed extraction pipeline.

        ocr
            Run the complete OCR pipeline. Image inputs are routed here
            directly and never enter PDF inspection/native extraction.
    """

    path = Path(
        pdf_path,
    ).expanduser().resolve()

    decision = route_statement_extraction(
        path,
    )

    if decision.route == "native_text":
        try:
            result = _process_native_statement(
                path,
                tenant_id=tenant_id,
                currency=currency,
                statement_year=statement_year,
                date_order=date_order,
                pipeline_version=pipeline_version,
            )

            return result, decision

        except ValueError:
            ocr_result = _process_with_ocr(
                path,
                currency=currency,
                statement_year=statement_year,
                date_order=date_order,
                dpi=dpi,
                language=language,
                page_segmentation_mode=(
                    page_segmentation_mode
                ),
                minimum_ocr_confidence=(
                    minimum_ocr_confidence
                ),
                pipeline_version=pipeline_version,
            )

            return (
                ocr_result,
                _ocr_fallback_decision(decision),
            )

    if decision.route == "mixed":
        result = process_mixed_statement(
            path,
            dpi=dpi,
            language=language,
            page_segmentation_mode=(
                page_segmentation_mode
            ),
            minimum_ocr_confidence=(
                minimum_ocr_confidence
            ),
            currency=currency,
            statement_year=statement_year,
            pipeline_version=pipeline_version,
        )

        return result, decision

    result = _process_with_ocr(
        path,
        currency=currency,
        statement_year=statement_year,
        date_order=date_order,
        dpi=dpi,
        language=language,
        page_segmentation_mode=(
            page_segmentation_mode
        ),
        minimum_ocr_confidence=(
            minimum_ocr_confidence
        ),
        pipeline_version=pipeline_version,
    )

    return result, decision
