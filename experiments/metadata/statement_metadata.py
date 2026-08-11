from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any


BoundingBox = dict[str, float | str]


@dataclass(frozen=True)
class MetadataSource:
    """
    Preserve the location and confidence of one extracted metadata value.

    The bounding box uses the same top-left PDF-coordinate system already
    produced by the native-text and OCR pipelines.
    """

    page_number: int
    bounding_box: BoundingBox
    line_text: str
    extraction_method: str
    confidence: float

    def __post_init__(self) -> None:
        if self.page_number < 1:
            raise ValueError(
                "Metadata source page_number must be at least 1."
            )

        if not self.line_text.strip():
            raise ValueError(
                "Metadata source line_text cannot be empty."
            )

        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                "Metadata source confidence must be between 0.0 and 1.0."
            )

        required_coordinates = {
            "x0",
            "y0",
            "x1",
            "y1",
            "page_width",
            "page_height",
            "coordinate_origin",
        }

        missing_coordinates = required_coordinates - set(
            self.bounding_box
        )

        if missing_coordinates:
            missing = ", ".join(
                sorted(missing_coordinates)
            )
            raise ValueError(
                f"Metadata source bounding box is missing: {missing}"
            )

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MetadataField:
    """One normalized metadata value and its extraction provenance."""

    value: str | Decimal | None
    confidence: float
    source: MetadataSource | None
    raw_value: str | None = None
    needs_review: bool = False

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                "Metadata field confidence must be between 0.0 and 1.0."
            )

        if self.value is None and self.source is not None:
            raise ValueError(
                "A missing metadata value cannot have a source."
            )

        if self.value is not None and self.source is None:
            raise ValueError(
                "An extracted metadata value must have a source."
            )

    def as_dict(self) -> dict[str, Any]:
        result = asdict(self)

        if isinstance(self.value, Decimal):
            result["value"] = format(self.value, "f")

        return result


@dataclass
class StatementMetadata:
    """
    Normalized statement-level metadata.

    This structure follows the existing canonical statement schema while
    preserving per-field confidence, raw text, source coordinates, review
    status, and balance-validation results.
    """

    bank_name: MetadataField
    country_code: MetadataField
    currency: MetadataField
    account_holder_name: MetadataField
    masked_account_number: MetadataField
    account_type: MetadataField
    statement_start_date: MetadataField
    statement_end_date: MetadataField
    opening_balance: MetadataField
    closing_balance: MetadataField

    languages: list[str] = field(default_factory=list)
    metadata_confidence: float = 0.0
    metadata_warnings: list[str] = field(default_factory=list)
    review_status: str = "pending"

    balance_change: Decimal | None = None
    balance_validation_status: str = "not_run"
    balance_warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not 0.0 <= self.metadata_confidence <= 1.0:
            raise ValueError(
                "metadata_confidence must be between 0.0 and 1.0."
            )

        allowed_review_statuses = {
            "pending",
            "review_required",
            "approved",
        }

        if self.review_status not in allowed_review_statuses:
            raise ValueError(
                "review_status must be pending, review_required, "
                "or approved."
            )

        allowed_balance_statuses = {
            "not_run",
            "passed",
            "review_required",
            "failed",
        }

        if self.balance_validation_status not in allowed_balance_statuses:
            raise ValueError(
                "balance_validation_status must be not_run, passed, "
                "review_required, or failed."
            )

        start_value = self.statement_start_date.value
        end_value = self.statement_end_date.value

        if isinstance(start_value, str) and isinstance(
            end_value,
            str,
        ):
            try:
                start_date = date.fromisoformat(start_value)
                end_date = date.fromisoformat(end_value)
            except ValueError:
                # Partial dates such as "October 10" cannot be compared
                # until the missing year is resolved.
                pass
            else:
                if start_date > end_date:
                    raise ValueError(
                        "Statement start date cannot be later "
                        "than end date."
                    )

    def as_dict(self) -> dict[str, Any]:
        """
        Convert metadata into a JSON-compatible dictionary.

        Decimal balances become strings so financial precision is preserved.
        """

        return {
            "bank_name": self.bank_name.as_dict(),
            "country_code": self.country_code.as_dict(),
            "languages": list(self.languages),
            "currency": self.currency.as_dict(),
            "account_holder_name": (
                self.account_holder_name.as_dict()
            ),
            "masked_account_number": (
                self.masked_account_number.as_dict()
            ),
            "account_type": self.account_type.as_dict(),
            "statement_start_date": (
                self.statement_start_date.as_dict()
            ),
            "statement_end_date": (
                self.statement_end_date.as_dict()
            ),
            "opening_balance": self.opening_balance.as_dict(),
            "closing_balance": self.closing_balance.as_dict(),
            "balance_change": (
                format(self.balance_change, "f")
                if self.balance_change is not None
                else None
            ),
            "balance_validation_status": (
                self.balance_validation_status
            ),
            "balance_warnings": list(self.balance_warnings),
            "metadata_confidence": round(
                self.metadata_confidence,
                4,
            ),
            "metadata_warnings": list(
                self.metadata_warnings
            ),
            "review_status": self.review_status,
        }


def empty_metadata_field() -> MetadataField:
    """Create a safe representation of an undetected field."""

    return MetadataField(
        value=None,
        confidence=0.0,
        source=None,
        raw_value=None,
        needs_review=True,
    )


def build_empty_statement_metadata() -> StatementMetadata:
    """Create an empty metadata result before extraction begins."""

    return StatementMetadata(
        bank_name=empty_metadata_field(),
        country_code=empty_metadata_field(),
        currency=empty_metadata_field(),
        account_holder_name=empty_metadata_field(),
        masked_account_number=empty_metadata_field(),
        account_type=empty_metadata_field(),
        statement_start_date=empty_metadata_field(),
        statement_end_date=empty_metadata_field(),
        opening_balance=empty_metadata_field(),
        closing_balance=empty_metadata_field(),
        languages=[],
        metadata_confidence=0.0,
        metadata_warnings=[
            "metadata_not_extracted",
        ],
        review_status="pending",
        balance_change=None,
        balance_validation_status="not_run",
        balance_warnings=[],
    )