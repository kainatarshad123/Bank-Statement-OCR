from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from experiments.transactions.normalize_transaction_amounts import (
    normalize_debit_credit_columns,
    normalize_signed_transaction_amount,
)
from experiments.transactions.normalize_transaction_balances import (
    normalize_transaction_balance,
)


def _decimal_text(
    value: Decimal | None,
) -> str | None:
    """
    Return a canonical decimal string without locale separators.
    """

    if value is None:
        return None

    return format(value, "f")


@dataclass(frozen=True)
class FallbackTransactionRow:
    """
    Provider-neutral transaction row returned by an external extractor.

    Provider values remain close to the source document.

    Recon's existing deterministic transaction normalization,
    validation, consolidation, and reconciliation pipeline remains
    authoritative.
    """

    date: str | None = None
    description: str | None = None

    debit: str | None = None
    credit: str | None = None
    amount: str | None = None
    balance: str | None = None

    currency: str | None = None

    page_number: int | None = None
    row_confidence: float | None = None

    source_bounding_box: dict[str, Any] | None = None

    provider_row_id: str | None = None

    def __post_init__(self) -> None:
        if (
            self.page_number is not None
            and self.page_number < 0
        ):
            raise ValueError(
                "page_number cannot be negative."
            )

        if self.row_confidence is not None:
            if not (
                0.0
                <= self.row_confidence
                <= 1.0
            ):
                raise ValueError(
                    "row_confidence must be between "
                    "0.0 and 1.0."
                )

        has_financial_value = any(
            value is not None
            and str(value).strip()
            for value in (
                self.debit,
                self.credit,
                self.amount,
                self.balance,
            )
        )

        has_identity_value = any(
            value is not None
            and str(value).strip()
            for value in (
                self.date,
                self.description,
            )
        )

        if (
            not has_financial_value
            and not has_identity_value
        ):
            raise ValueError(
                "Fallback transaction row cannot "
                "be completely empty."
            )

    def as_recon_record(
        self,
    ) -> dict[str, Any]:
        """
        Convert one provider row into the raw transaction structure used
        by Recon's consolidation, normalization, and reconciliation
        pipeline.

        Raw provider values are preserved under raw_* fields.

        Compatibility aliases consumed by consolidation are normalized
        through Recon's existing deterministic amount and balance
        normalizers.
        """

        record: dict[str, Any] = {
            "fallback_provider_row": True,
        }

        # ----------------------------------------------------
        # Date
        # ----------------------------------------------------

        if self.date is not None:
            date_text = str(
                self.date
            ).strip()

            if date_text:
                record["raw_date"] = date_text
                record[
                    "transaction_date"
                ] = date_text

        # ----------------------------------------------------
        # Description
        # ----------------------------------------------------

        if self.description is not None:
            description_text = str(
                self.description
            ).strip()

            if description_text:
                record[
                    "raw_description"
                ] = description_text

                record[
                    "cleaned_description"
                ] = description_text

        # ----------------------------------------------------
        # Raw amount values
        # ----------------------------------------------------

        debit_text = (
            str(self.debit).strip()
            if self.debit is not None
            else ""
        )

        credit_text = (
            str(self.credit).strip()
            if self.credit is not None
            else ""
        )

        amount_text = (
            str(self.amount).strip()
            if self.amount is not None
            else ""
        )

        if debit_text:
            record[
                "raw_debit"
            ] = debit_text

        if credit_text:
            record[
                "raw_credit"
            ] = credit_text

        if amount_text:
            record[
                "raw_amount"
            ] = amount_text

        # ----------------------------------------------------
        # Canonical amount aliases for consolidation
        # ----------------------------------------------------

        canonical_debit: str | None = None
        canonical_credit: str | None = None
        canonical_signed_amount: str | None = None

        if debit_text or credit_text:
            normalized_amount = (
                normalize_debit_credit_columns(
                    debit_text or None,
                    credit_text or None,
                )
            )

            if normalized_amount.is_valid:
                canonical_debit = (
                    _decimal_text(
                        normalized_amount.debit
                    )
                )

                canonical_credit = (
                    _decimal_text(
                        normalized_amount.credit
                    )
                )

                if canonical_debit is not None:
                    canonical_signed_amount = (
                        f"-{canonical_debit}"
                    )

                elif canonical_credit is not None:
                    canonical_signed_amount = (
                        canonical_credit
                    )

        elif amount_text:
            normalized_amount = (
                normalize_signed_transaction_amount(
                    amount_text
                )
            )

            if normalized_amount.is_valid:
                canonical_debit = (
                    _decimal_text(
                        normalized_amount.debit
                    )
                )

                canonical_credit = (
                    _decimal_text(
                        normalized_amount.credit
                    )
                )

                if canonical_debit is not None:
                    canonical_signed_amount = (
                        f"-{canonical_debit}"
                    )

                elif canonical_credit is not None:
                    canonical_signed_amount = (
                        canonical_credit
                    )

        if canonical_debit is not None:
            record["debit"] = canonical_debit

        if canonical_credit is not None:
            record["credit"] = canonical_credit

        if canonical_signed_amount is not None:
            record[
                "signed_amount"
            ] = canonical_signed_amount

        # ----------------------------------------------------
        # Running balance
        # ----------------------------------------------------

        has_valid_running_balance = False

        if self.balance is not None:
            balance_text = str(
                self.balance
            ).strip()

            if balance_text:
                # Preserve the original provider value.
                record[
                    "raw_balance"
                ] = balance_text

                normalized_balance = (
                    normalize_transaction_balance(
                        balance_text
                    )
                )

                canonical_balance = (
                    _decimal_text(
                        normalized_balance.balance
                    )
                )

                if (
                    normalized_balance.is_valid
                    and canonical_balance is not None
                ):
                    # consolidate_transactions() expects a
                    # Decimal-compatible running_balance value.
                    record[
                        "running_balance"
                    ] = canonical_balance

                    has_valid_running_balance = True

        # ----------------------------------------------------
        # Consolidation compatibility
        # ----------------------------------------------------

        # When a valid running balance exists, this is a primary
        # ledger row. Do not attach an amount_interpretation marker
        # that could interfere with ledger-row detection.
        #
        # When there is no usable running balance but there is a valid
        # amount, mark it as an explicit-column transaction so Recon's
        # existing detail-only preservation path retains it.

        if not has_valid_running_balance:
            if (
                canonical_debit is not None
                or canonical_credit is not None
            ):
                record[
                    "amount_interpretation"
                ] = "explicit_columns"

        # ----------------------------------------------------
        # Currency
        # ----------------------------------------------------

        if self.currency is not None:
            currency_text = str(
                self.currency
            ).strip()

            if currency_text:
                record[
                    "currency"
                ] = currency_text

        # ----------------------------------------------------
        # Source / provenance
        # ----------------------------------------------------

        if self.page_number is not None:
            record[
                "page_number"
            ] = self.page_number

        if self.row_confidence is not None:
            record[
                "row_confidence"
            ] = self.row_confidence

        if self.source_bounding_box is not None:
            record[
                "source_bounding_box"
            ] = dict(
                self.source_bounding_box
            )

        if self.provider_row_id is not None:
            provider_row_id = str(
                self.provider_row_id
            ).strip()

            if provider_row_id:
                record[
                    "provider_row_id"
                ] = provider_row_id

        return record

    def as_dict(
        self,
    ) -> dict[str, Any]:
        return {
            "date": self.date,
            "description": self.description,
            "debit": self.debit,
            "credit": self.credit,
            "amount": self.amount,
            "balance": self.balance,
            "currency": self.currency,
            "page_number": self.page_number,
            "row_confidence": self.row_confidence,
            "source_bounding_box": (
                dict(
                    self.source_bounding_box
                )
                if self.source_bounding_box is not None
                else None
            ),
            "provider_row_id": self.provider_row_id,
        }


@dataclass
class FallbackExtractionResult:
    """
    Provider-neutral result returned by a multilingual extraction service.

    This object contains extraction data only.

    It deliberately does NOT contain:
        - reconciliation status
        - processing status
        - calculated closing balance decisions
        - final statement confidence
        - is_reconciled

    Those remain Recon responsibilities.
    """

    provider: str
    provider_model: str

    detected_language: str | None = None
    detected_language_confidence: float | None = None

    metadata: dict[str, Any] = field(
        default_factory=dict
    )

    transactions: list[
        FallbackTransactionRow
    ] = field(
        default_factory=list
    )

    provider_confidence: float | None = None

    warnings: list[str] = field(
        default_factory=list
    )

    raw_response_id: str | None = None

    def __post_init__(
        self,
    ) -> None:
        if not self.provider.strip():
            raise ValueError(
                "provider cannot be empty."
            )

        if not self.provider_model.strip():
            raise ValueError(
                "provider_model cannot be empty."
            )

        if (
            self.detected_language_confidence
            is not None
        ):
            if not (
                0.0
                <= self.detected_language_confidence
                <= 1.0
            ):
                raise ValueError(
                    "detected_language_confidence "
                    "must be between 0.0 and 1.0."
                )

        if self.provider_confidence is not None:
            if not (
                0.0
                <= self.provider_confidence
                <= 1.0
            ):
                raise ValueError(
                    "provider_confidence must be "
                    "between 0.0 and 1.0."
                )

        if not isinstance(
            self.metadata,
            dict,
        ):
            raise TypeError(
                "metadata must be a dictionary."
            )

        if not isinstance(
            self.transactions,
            list,
        ):
            raise TypeError(
                "transactions must be a list."
            )

        for transaction in self.transactions:
            if not isinstance(
                transaction,
                FallbackTransactionRow,
            ):
                raise TypeError(
                    "transactions must contain "
                    "FallbackTransactionRow objects."
                )

        if not isinstance(
            self.warnings,
            list,
        ):
            raise TypeError(
                "warnings must be a list."
            )

    @property
    def transaction_count(
        self,
    ) -> int:
        return len(
            self.transactions
        )

    def recon_transaction_records(
        self,
    ) -> list[dict[str, Any]]:
        """
        Return raw transaction dictionaries consumable by
        reconcile_statement().
        """

        return [
            transaction.as_recon_record()
            for transaction
            in self.transactions
        ]

    def as_dict(
        self,
    ) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "provider_model": self.provider_model,
            "detected_language": (
                self.detected_language
            ),
            "detected_language_confidence": (
                self.detected_language_confidence
            ),
            "metadata": dict(
                self.metadata
            ),
            "transactions": [
                transaction.as_dict()
                for transaction
                in self.transactions
            ],
            "transaction_count": (
                self.transaction_count
            ),
            "provider_confidence": (
                self.provider_confidence
            ),
            "warnings": list(
                self.warnings
            ),
            "raw_response_id": (
                self.raw_response_id
            ),
        }