from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any, Literal


TransactionType = Literal[
    "debit",
    "credit",
    "unknown",
]

TransactionStatus = Literal[
    "valid",
    "review_required",
    "invalid",
]

BoundingBox = dict[str, float | str]


@dataclass(frozen=True)
class TransactionSource:
    """
    Preserve the location and extraction details of a transaction.

    The bounding box uses the same top-left coordinate system produced by
    the native-PDF and OCR pipelines.

    Manual transactions use page_number=0 and coordinate_origin="manual"
    because they do not correspond to a real PDF/OCR source location.
    """

    page_number: int
    bounding_box: BoundingBox | None
    extraction_method: str
    source_text: str
    confidence: float

    def __post_init__(self) -> None:
        is_manual = self.extraction_method == "manual"

        if is_manual:
            if self.page_number != 0:
                raise ValueError(
                    "Manual transaction source page_number must be 0."
                )
        elif self.page_number < 1:
            raise ValueError(
                "Transaction source page_number must be at least 1."
            )

        if not self.source_text.strip():
            raise ValueError(
                "Transaction source_text cannot be empty."
            )

        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                "Transaction source confidence must be between 0.0 and 1.0."
            )

        if self.bounding_box is None:
            if is_manual:
                raise ValueError(
                    "Manual transaction source requires a bounding box."
                )

            # Provider/fallback transactions may have truthful page-level
            # provenance without a precise row box. Do not fabricate geometry.
            return

        required_coordinates = {
            "x0",
            "y0",
            "x1",
            "y1",
            "page_width",
            "page_height",
            "coordinate_origin",
        }

        missing = required_coordinates - set(self.bounding_box)

        if missing:
            raise ValueError(
                "Transaction bounding box is missing: "
                + ", ".join(sorted(missing))
            )

        if is_manual:
            coordinate_origin = self.bounding_box.get(
                "coordinate_origin"
            )

            if coordinate_origin != "manual":
                raise ValueError(
                    "Manual transaction source must use "
                    "coordinate_origin='manual'."
                )

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NormalizedTransaction:
    """
    Canonical transaction representation used by all extraction methods.
    """

    transaction_index: int
    transaction_date: str | None
    description: str
    transaction_type: TransactionType
    amount: Decimal | None
    debit: Decimal | None
    credit: Decimal | None
    balance: Decimal | None
    currency: str | None
    source: TransactionSource

    raw_date: str | None = None
    raw_description: str | None = None
    raw_amount: str | None = None

    confidence: float = 0.0
    status: TransactionStatus = "review_required"
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.transaction_index < 1:
            raise ValueError(
                "transaction_index must be at least 1."
            )

        if not self.description.strip():
            raise ValueError(
                "Transaction description cannot be empty."
            )

        if self.transaction_type not in {
            "debit",
            "credit",
            "unknown",
        }:
            raise ValueError(
                "transaction_type must be debit, credit, or unknown."
            )

        if self.status not in {
            "valid",
            "review_required",
            "invalid",
        }:
            raise ValueError(
                "status must be valid, review_required, or invalid."
            )

        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                "Transaction confidence must be between 0.0 and 1.0."
            )

        if (
            self.debit is not None
            and self.credit is not None
        ):
            raise ValueError(
                "A transaction cannot contain both debit and credit."
            )

        if (
            self.transaction_type == "debit"
            and self.credit is not None
        ):
            raise ValueError(
                "Debit transactions cannot contain a credit value."
            )

        if (
            self.transaction_type == "credit"
            and self.debit is not None
        ):
            raise ValueError(
                "Credit transactions cannot contain a debit value."
            )

    def as_dict(self) -> dict[str, Any]:
        return {
            "transaction_index": self.transaction_index,
            "transaction_date": self.transaction_date,
            "description": self.description,
            "transaction_type": self.transaction_type,
            "amount": self._decimal_to_string(
                self.amount
            ),
            "debit": self._decimal_to_string(
                self.debit
            ),
            "credit": self._decimal_to_string(
                self.credit
            ),
            "balance": self._decimal_to_string(
                self.balance
            ),
            "currency": self.currency,
            "source": self.source.as_dict(),
            "raw_date": self.raw_date,
            "raw_description": self.raw_description,
            "raw_amount": self.raw_amount,
            "confidence": round(
                self.confidence,
                4,
            ),
            "status": self.status,
            "warnings": list(
                self.warnings
            ),
        }

    @staticmethod
    def _decimal_to_string(
        value: Decimal | None,
    ) -> str | None:
        if value is None:
            return None

        return format(
            value,
            "f",
        )