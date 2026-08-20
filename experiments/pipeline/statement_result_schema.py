from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


ProcessingStatus = Literal[
    "completed",
    "review_required",
    "failed",
]


@dataclass(frozen=True)
class DocumentInformation:
    """
    Identify the source document processed by the unified pipeline.
    """

    document_id: str
    statement_id: str
    account_id: str
    source_path: str
    page_count: int
    extraction_method: str

    def __post_init__(self) -> None:
        required_text_fields = {
            "document_id": self.document_id,
            "statement_id": self.statement_id,
            "account_id": self.account_id,
            "source_path": self.source_path,
            "extraction_method": self.extraction_method,
        }

        for field_name, value in required_text_fields.items():
            if not value.strip():
                raise ValueError(
                    f"{field_name} cannot be empty."
                )

        if self.page_count < 1:
            raise ValueError(
                "page_count must be at least 1."
            )

    def as_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "statement_id": self.statement_id,
            "account_id": self.account_id,
            "source_path": self.source_path,
            "page_count": self.page_count,
            "extraction_method": self.extraction_method,
        }


@dataclass
class FinalStatementResult:
    """
    Canonical output of the complete bank-statement processing pipeline.

    The result combines document identity, metadata, normalized transactions,
    consolidation statistics, financial reconciliation, warnings, and the
    final processing status.
    """

    document: DocumentInformation
    metadata: dict[str, Any]
    transactions: list[dict[str, Any]]
    consolidation: dict[str, Any]
    reconciliation: dict[str, Any]

    processing_status: ProcessingStatus
    warnings: list[str] = field(default_factory=list)

    schema_version: str = "1.0.0"
    pipeline_version: str = "0.1.0"

    def __post_init__(self) -> None:
        if self.processing_status not in {
            "completed",
            "review_required",
            "failed",
        }:
            raise ValueError(
                "processing_status must be completed, "
                "review_required, or failed."
            )

        if not self.schema_version.strip():
            raise ValueError(
                "schema_version cannot be empty."
            )

        if not self.pipeline_version.strip():
            raise ValueError(
                "pipeline_version cannot be empty."
            )

        if not isinstance(self.metadata, dict):
            raise TypeError(
                "metadata must be a dictionary."
            )

        if not isinstance(self.transactions, list):
            raise TypeError(
                "transactions must be a list."
            )

        if not isinstance(self.consolidation, dict):
            raise TypeError(
                "consolidation must be a dictionary."
            )

        if not isinstance(self.reconciliation, dict):
            raise TypeError(
                "reconciliation must be a dictionary."
            )

        if (
            self.processing_status == "failed"
            and not self.warnings
        ):
            raise ValueError(
                "A failed result must include at least one warning."
            )

    @property
    def transaction_count(self) -> int:
        return len(self.transactions)

    @property
    def is_reconciled(self) -> bool:
        reconciled_value = self.reconciliation.get(
            "is_reconciled"
        )

        if isinstance(reconciled_value, bool):
            return reconciled_value

        # Backward compatibility for older stored results that predate
        # the explicit reconciliation boolean.
        return (
            self.reconciliation.get("status")
            == "reconciled"
        )

    @property
    def requires_review(self) -> bool:
        return self.processing_status == "review_required"

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "pipeline_version": self.pipeline_version,
            "document": self.document.as_dict(),
            "metadata": dict(self.metadata),
            "transactions": [
                dict(transaction)
                for transaction in self.transactions
            ],
            "consolidation": dict(
                self.consolidation
            ),
            "reconciliation": dict(
                self.reconciliation
            ),
            "transaction_count": self.transaction_count,
            "processing_status": self.processing_status,
            "is_reconciled": self.is_reconciled,
            "requires_review": self.requires_review,
            "warnings": list(self.warnings),
        }