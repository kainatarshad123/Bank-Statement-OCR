from __future__ import annotations

from pathlib import Path

from experiments.metadata.extract_statement_metadata import (
    extract_statement_metadata,
)
from experiments.pipeline.extract_mixed_statement import (
    extract_mixed_statement,
)
from experiments.pipeline.process_statement import (
    _collect_warnings,
    _determine_processing_status,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)
from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


def process_mixed_statement(
    pdf_path: str | Path,
    *,
    dpi: int = 300,
    language: str = "eng",
    page_segmentation_mode: int = 6,
    minimum_ocr_confidence: float = 0.20,
    currency: str | None = None,
    statement_year: int | None = None,
    pipeline_version: str = "0.4.0",
) -> FinalStatementResult:
    extraction = extract_mixed_statement(
        pdf_path,
        dpi=dpi,
        language=language,
        page_segmentation_mode=page_segmentation_mode,
        minimum_ocr_confidence=minimum_ocr_confidence,
        currency=currency,
    )

    metadata_result = extract_statement_metadata(
        list(extraction.lines)
    )
    metadata = metadata_result.as_dict()

    transactions = extraction.parser_result.get(
        "transactions",
        [],
    )

    reconciliation_result = reconcile_statement(
        transactions,
        metadata,
        statement_year=statement_year,
        extraction_method="mixed",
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
        document_id=extraction.document_id,
        statement_id=extraction.statement_id,
        account_id=extraction.account_id,
        source_path=extraction.source_path,
        page_count=extraction.page_count,
        extraction_method="mixed",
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