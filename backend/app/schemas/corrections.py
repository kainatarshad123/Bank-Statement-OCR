from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


CorrectionField = Literal[
    "transaction_date",
    "description",
    "debit",
    "credit",
    "balance",
]


class TransactionCorrectionRequest(BaseModel):
    """Human correction applied to one canonical transaction."""

    transaction_date: str | None = None
    description: str | None = None
    debit: str | None = None
    credit: str | None = None
    balance: str | None = None

    reason: str | None = Field(
        default=None,
        max_length=500,
        description=(
            "Optional explanation for the manual correction."
        ),
    )

    @model_validator(mode="after")
    def validate_correction(
        self,
    ) -> "TransactionCorrectionRequest":
        editable_fields = {
            "transaction_date",
            "description",
            "debit",
            "credit",
            "balance",
        }

        changed_fields = (
            self.model_fields_set
            & editable_fields
        )

        if not changed_fields:
            raise ValueError(
                "At least one transaction field must be corrected."
            )

        if "description" in changed_fields:
            if (
                self.description is None
                or not self.description.strip()
            ):
                raise ValueError(
                    "description cannot be empty."
                )

        if (
            "debit" in changed_fields
            and "credit" in changed_fields
            and self.debit is not None
            and self.credit is not None
        ):
            raise ValueError(
                "A correction cannot set both debit and credit."
            )

        return self


class TransactionCorrectionResponse(BaseModel):
    """Response returned after a transaction correction is persisted."""

    statement_id: str
    transaction_index: int
    corrected_fields: list[str]

    processing_status: str
    reconciliation_status: str | None

    transaction: dict[str, Any]
    reconciliation: dict[str, Any]


class TransactionAdditionRequest(BaseModel):
    """Human-created transaction added to a processed statement."""

    transaction_date: str

    description: str

    debit: str | None = None

    credit: str | None = None

    balance: str | None = None

    insert_after_transaction_index: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Insert after this transaction index. "
            "Use 0 to insert at the beginning. "
            "If omitted, append to the end of the ledger."
        ),
    )

    reason: str | None = Field(
        default=None,
        max_length=500,
        description=(
            "Optional explanation for manually "
            "adding the transaction."
        ),
    )

    @model_validator(mode="after")
    def validate_addition(
        self,
    ) -> "TransactionAdditionRequest":
        if not self.transaction_date.strip():
            raise ValueError(
                "transaction_date cannot be empty."
            )

        if not self.description.strip():
            raise ValueError(
                "description cannot be empty."
            )

        if (
            self.debit is None
            and self.credit is None
        ):
            raise ValueError(
                "A transaction must contain either "
                "debit or credit."
            )

        if (
            self.debit is not None
            and self.credit is not None
        ):
            raise ValueError(
                "A transaction cannot contain both "
                "debit and credit."
            )

        return self


class TransactionAdditionResponse(BaseModel):
    """Response returned after a manual transaction is persisted."""

    statement_id: str

    transaction_index: int

    processing_status: str

    reconciliation_status: str | None

    transaction: dict[str, Any]

    reconciliation: dict[str, Any]


class TransactionDeletionRequest(BaseModel):
    """Optional reviewer context for deleting one transaction."""

    reason: str | None = Field(
        default=None,
        max_length=500,
        description=(
            "Optional explanation for manually "
            "deleting the transaction."
        ),
    )


class TransactionDeletionResponse(BaseModel):
    """Response returned after a transaction deletion is persisted."""

    statement_id: str

    deleted_transaction_index: int

    remaining_transaction_count: int

    processing_status: str

    reconciliation_status: str | None

    deleted_transaction: dict[str, Any]

    reconciliation: dict[str, Any]