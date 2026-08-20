from __future__ import annotations

from dotenv import load_dotenv

import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Any

import fitz
from PIL import Image
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from experiments.fallback.provider import (
    FallbackExtractionRequest,
    FallbackProviderError,
)
from experiments.fallback.schema import (
    FallbackExtractionResult,
    FallbackTransactionRow,
)
from experiments.metadata.normalize_statement_balances import (
    normalize_statement_balance,
)


load_dotenv()


SUPPORTED_SUFFIXES = frozenset(
    {
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".tif",
        ".tiff",
    }
)


MIME_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}


class GeminiTransactionRow(BaseModel):
    """
    Structured transaction row requested from Gemini.

    Values remain strings because Recon performs the authoritative
    normalization of dates and financial amounts afterward.
    """

    date: str | None = None
    description: str | None = None

    debit: str | None = None
    credit: str | None = None
    amount: str | None = None
    balance: str | None = None

    currency: str | None = None

    page_number: int | None = Field(
        default=None,
        ge=1,
    )

    row_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class GeminiStatementExtraction(BaseModel):
    """
    Strict structured extraction response requested from Gemini.

    This schema intentionally excludes reconciliation and final
    processing decisions.
    """

    detected_language: str | None = None

    detected_language_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    bank_name: str | None = None
    account_holder: str | None = None
    account_number: str | None = None
    account_type: str | None = None

    currency: str | None = None

    statement_start_date: str | None = None
    statement_end_date: str | None = None

    opening_balance: str | None = None
    closing_balance: str | None = None

    transactions: list[GeminiTransactionRow]

    extraction_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    warnings: list[str] = Field(
        default_factory=list,
    )



def _normalize_provider_statement_balance(
    raw_value: str,
    *,
    expected_currency: str | None,
):
    """
    Normalize a provider-returned statement balance using Recon's
    deterministic balance normalizer.

    Gemini may occasionally include the already-extracted ISO currency
    code inside a balance field, for example::

        10,000.00 EUR
        EUR 10,000.00

    Recon's canonical balance parser intentionally expects the currency
    as a separate field (or as a supported symbol). We therefore make
    one conservative retry: if the first parse fails, remove only the
    exact expected three-letter ISO currency code when it appears as a
    standalone token, then run the same deterministic normalizer again.

    The original provider text is still preserved separately as
    ``raw_value`` by ``_build_metadata``.
    """

    normalized = normalize_statement_balance(
        raw_value,
        expected_currency=expected_currency,
    )

    if normalized.is_valid:
        return normalized

    if expected_currency is None:
        return normalized

    currency_code = str(
        expected_currency
    ).strip().upper()

    if (
        len(currency_code) != 3
        or not currency_code.isascii()
        or not currency_code.isalpha()
    ):
        return normalized

    stripped = re.sub(
        rf"(?<![A-Za-z]){re.escape(currency_code)}(?![A-Za-z])",
        " ",
        raw_value,
        flags=re.IGNORECASE,
    )
    stripped = " ".join(
        stripped.split()
    )

    if (
        not stripped
        or stripped == raw_value
    ):
        return normalized

    retry = normalize_statement_balance(
        stripped,
        expected_currency=currency_code,
    )

    if retry.is_valid:
        return retry

    return normalized

def _build_metadata(
    extraction: GeminiStatementExtraction,
) -> dict[str, Any]:
    """
    Convert Gemini metadata candidates into Recon-compatible metadata.

    Raw provider values are preserved for provenance, while financial
    balances are normalized through Recon's existing deterministic
    balance normalizer before reconciliation.
    """

    metadata: dict[str, Any] = {}

    confidence = (
        extraction.extraction_confidence
        if extraction.extraction_confidence is not None
        else 0.70
    )

    metadata_warnings: list[str] = []
    balance_warnings: list[str] = []

    # Non-balance metadata remains provider-derived.
    candidate_fields = {
        "bank_name": extraction.bank_name,
        "account_holder": extraction.account_holder,
        "account_number": extraction.account_number,
        "account_type": extraction.account_type,
        "currency": extraction.currency,
        "statement_start_date": (
            extraction.statement_start_date
        ),
        "statement_end_date": (
            extraction.statement_end_date
        ),
    }

    for field_name, value in candidate_fields.items():
        if value is None:
            continue

        cleaned = str(value).strip()

        if not cleaned:
            continue

        metadata[field_name] = {
            "value": cleaned,
            "confidence": confidence,
            "source": "multilingual_api_fallback",
            "raw_value": cleaned,
            "needs_review": True,
        }

    # Normalize statement-level balances before handing them to Recon's
    # strict Decimal-based reconciliation layer.
    expected_currency: str | None = None

    if extraction.currency is not None:
        currency_text = str(
            extraction.currency
        ).strip()

        if currency_text:
            expected_currency = currency_text

    balance_candidates = {
        "opening_balance": extraction.opening_balance,
        "closing_balance": extraction.closing_balance,
    }

    for field_name, raw_value in balance_candidates.items():
        if raw_value is None:
            continue

        cleaned = str(raw_value).strip()

        if not cleaned:
            continue

        normalized = _normalize_provider_statement_balance(
            cleaned,
            expected_currency=expected_currency,
        )

        canonical_value = (
            normalized.normalized_value
            if (
                normalized.is_valid
                and normalized.normalized_value is not None
            )
            else cleaned
        )

        metadata[field_name] = {
            "value": canonical_value,
            "confidence": confidence,
            "source": "multilingual_api_fallback",
            "raw_value": cleaned,
            "needs_review": (
                normalized.needs_review
                or not normalized.is_valid
            ),
        }

        if normalized.warning:
            prefix = (
                "opening"
                if field_name == "opening_balance"
                else "closing"
            )
            warning = f"{prefix}_{normalized.warning}"

            if warning not in balance_warnings:
                balance_warnings.append(warning)

    metadata["metadata_warnings"] = metadata_warnings
    metadata["balance_warnings"] = balance_warnings

    return metadata

def _full_page_box(
    width: float,
    height: float,
) -> dict[str, float | str]:
    if width <= 0 or height <= 0:
        raise ValueError(
            "Document page dimensions must be positive."
        )

    return {
        "x0": 0.0,
        "y0": 0.0,
        "x1": float(width),
        "y1": float(height),
        "page_width": float(width),
        "page_height": float(height),
        "coordinate_origin": "top_left",
    }


def _document_page_boxes(
    path: Path,
) -> dict[int, dict[str, float | str]]:
    """
    Derive truthful page-level source geometry from the local input file.

    Gemini currently returns a source page number but not Recon's exact
    row bounding-box contract. Rather than fabricate transaction-level
    coordinates, the fallback records the full source page as a coarse
    bounding box. This preserves valid provenance while making the lower
    precision explicit through a result warning.
    """

    suffix = path.suffix.lower()
    page_boxes: dict[int, dict[str, float | str]] = {}

    if suffix == ".pdf":
        with fitz.open(path) as document:
            for page_index in range(document.page_count):
                page = document.load_page(page_index)
                rect = page.rect
                page_boxes[page_index + 1] = _full_page_box(
                    rect.width,
                    rect.height,
                )

    else:
        with Image.open(path) as image:
            page_number = 1

            while True:
                width, height = image.size
                page_boxes[page_number] = _full_page_box(
                    float(width),
                    float(height),
                )

                try:
                    image.seek(image.tell() + 1)
                except EOFError:
                    break

                page_number += 1

    if not page_boxes:
        raise ValueError(
            "The fallback source document contains no readable pages."
        )

    return page_boxes


def _transaction_from_gemini(
    row: GeminiTransactionRow,
    *,
    page_boxes: dict[int, dict[str, float | str]],
) -> FallbackTransactionRow:
    page_number = row.page_number

    if page_number is None:
        if len(page_boxes) == 1:
            page_number = 1
        else:
            raise ValueError(
                "Gemini omitted the source page number for a "
                "transaction in a multi-page statement."
            )

    if page_number not in page_boxes:
        raise ValueError(
            "Gemini returned a transaction page number outside "
            "the source document page range."
        )

    return FallbackTransactionRow(
        date=row.date,
        description=row.description,
        debit=row.debit,
        credit=row.credit,
        amount=row.amount,
        balance=row.balance,
        currency=row.currency,
        page_number=page_number,
        row_confidence=row.row_confidence,
        # Gemini supplies page provenance, not Recon's precise row geometry.
        # Do not misrepresent a full-page box as transaction-level evidence.
        source_bounding_box=None,
    )


class GeminiFallbackProvider:
    """
    Multilingual bank-statement extraction provider backed by Gemini.

    Gemini performs document understanding and extraction only.

    Recon remains authoritative for:
        - transaction normalization
        - date interpretation
        - debit/credit interpretation
        - financial validation
        - running-balance validation
        - statement reconciliation
        - final processing status
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = "gemini-3.5-flash-lite",
    ) -> None:
        resolved_key = (
            api_key
            or os.getenv("GEMINI_API_KEY")
        )

        if not resolved_key:
            raise FallbackProviderError(
                code="provider_not_configured",
                message=(
                    "Gemini fallback is not configured. "
                    "GEMINI_API_KEY is missing."
                ),
                provider="gemini",
                retryable=False,
            )

        self._model = model

        self._client = genai.Client(
            api_key=resolved_key,
        )

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model

    def extract_statement(
        self,
        request: FallbackExtractionRequest,
    ) -> FallbackExtractionResult:
        path = Path(
            request.statement_path
        ).expanduser().resolve()

        if not path.exists():
            raise FallbackProviderError(
                code="request_failed",
                message=(
                    "The statement file could not be found "
                    "for Gemini fallback extraction."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        if not path.is_file():
            raise FallbackProviderError(
                code="request_failed",
                message=(
                    "The Gemini fallback input is not a file."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        suffix = path.suffix.lower()

        if suffix not in SUPPORTED_SUFFIXES:
            raise FallbackProviderError(
                code="unsupported_file_type",
                message=(
                    "Gemini fallback supports PDF, PNG, JPG, "
                    "JPEG, TIF, and TIFF statement inputs."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        mime_type = MIME_TYPES.get(suffix)

        if mime_type is None:
            guessed_mime, _ = mimetypes.guess_type(
                str(path)
            )
            mime_type = (
                guessed_mime
                or "application/octet-stream"
            )

        try:
            page_boxes = _document_page_boxes(path)
        except Exception as error:
            raise FallbackProviderError(
                code="request_failed",
                message=(
                    "Recon could not determine source page geometry "
                    "for Gemini fallback extraction."
                ),
                provider=self.provider_name,
                retryable=False,
            ) from error

        try:
            document_bytes = path.read_bytes()
        except OSError as error:
            raise FallbackProviderError(
                code="request_failed",
                message=(
                    "The statement file could not be read "
                    "for Gemini fallback extraction."
                ),
                provider=self.provider_name,
                retryable=False,
            ) from error

        prompt = self._build_prompt(
            request
        )

        max_attempts = 3
        retry_delays = (2.0, 5.0)

        response = None

        for attempt in range(1, max_attempts + 1):
            try:
                response = self._client.models.generate_content(
                    model=self._model,
                    contents=[
                        types.Part.from_bytes(
                            data=document_bytes,
                            mime_type=mime_type,
                        ),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=GeminiStatementExtraction,
                    ),
                )
                break

            except Exception as error:
                provider_error = self._convert_provider_error(
                    error
                )

                if (
                    not provider_error.retryable
                    or attempt >= max_attempts
                ):
                    raise provider_error from error

                time.sleep(
                    retry_delays[attempt - 1]
                )

        if response is None:
            raise FallbackProviderError(
                code="request_failed",
                message=(
                    "Gemini fallback extraction failed "
                    "after retry attempts."
                ),
                provider=self.provider_name,
                retryable=True,
            )

        parsed = response.parsed

        if parsed is None:
            raise FallbackProviderError(
                code="invalid_provider_response",
                message=(
                    "Gemini returned no structured statement "
                    "extraction result."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        if isinstance(
            parsed,
            GeminiStatementExtraction,
        ):
            extraction = parsed
        elif isinstance(parsed, dict):
            try:
                extraction = (
                    GeminiStatementExtraction.model_validate(
                        parsed
                    )
                )
            except Exception as error:
                raise FallbackProviderError(
                    code="invalid_provider_response",
                    message=(
                        "Gemini returned structured data that "
                        "did not match Recon's fallback schema."
                    ),
                    provider=self.provider_name,
                    retryable=False,
                ) from error
        else:
            raise FallbackProviderError(
                code="invalid_provider_response",
                message=(
                    "Gemini returned an unsupported structured "
                    "response type."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        try:
            transactions = [
                _transaction_from_gemini(
                    row,
                    page_boxes=page_boxes,
                )
                for row in extraction.transactions
            ]
        except ValueError as error:
            raise FallbackProviderError(
                code="invalid_provider_response",
                message=str(error),
                provider=self.provider_name,
                retryable=False,
            ) from error

        if not transactions:
            raise FallbackProviderError(
                code="invalid_provider_response",
                message=(
                    "Gemini did not extract any transaction rows."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        response_id = getattr(
            response,
            "response_id",
            None,
        )

        return FallbackExtractionResult(
            provider=self.provider_name,
            provider_model=self.model_name,
            detected_language=(
                extraction.detected_language
            ),
            detected_language_confidence=(
                extraction.detected_language_confidence
            ),
            metadata=_build_metadata(
                extraction
            ),
            transactions=transactions,
            provider_confidence=(
                extraction.extraction_confidence
            ),
            warnings=list(
                dict.fromkeys(
                    [
                        *extraction.warnings,
                        "fallback_source_geometry_page_level",
                    ]
                )
            ),
            raw_response_id=(
                str(response_id)
                if response_id is not None
                else None
            ),
        )

    def _build_prompt(
        self,
        request: FallbackExtractionRequest,
    ) -> str:
        instructions = [
            (
                "Extract bank-statement information from the "
                "attached document."
            ),
            (
                "The document may be written in any language "
                "or contain multiple languages."
            ),
            (
                "Read transaction tables using the visual "
                "document layout, not only plain text order."
            ),
            (
                "Preserve dates and monetary values close to "
                "how they appear in the source document."
            ),
            (
                "Do not calculate or invent missing transaction "
                "amounts, balances, dates, or descriptions."
            ),
            (
                "Do not determine whether the statement "
                "reconciles."
            ),
            (
                "Do not infer a transaction that is not visibly "
                "supported by the document."
            ),
            (
                "When debit and credit are separate columns, "
                "keep them separate."
            ),
            (
                "When the document contains only one signed "
                "amount column, use the amount field instead."
            ),
            (
                "For each transaction, provide its source page "
                "number using 1-based page numbering."
            ),
            (
                "Confidence values must represent extraction "
                "confidence only, not financial correctness."
            ),
        ]

        if request.language_hint:
            instructions.append(
                "Language hint supplied by Recon: "
                f"{request.language_hint}."
            )

        if request.currency:
            instructions.append(
                "Currency hint supplied by Recon: "
                f"{request.currency}."
            )

        if request.statement_year:
            instructions.append(
                "Statement year hint supplied by Recon: "
                f"{request.statement_year}."
            )

        instructions.append(
            "Date-order hint supplied by Recon: "
            f"{request.date_order}."
        )

        return "\n".join(instructions)

    def _convert_provider_error(
        self,
        error: Exception,
    ) -> FallbackProviderError:
        """
        Convert vendor-specific exceptions into Recon's stable provider
        error contract without exposing raw API details upstream.
        """

        error_name = type(error).__name__.lower()
        error_text = str(error).lower()

        if (
            "429" in error_text
            or "rate" in error_text
            and "limit" in error_text
        ):
            return FallbackProviderError(
                code="rate_limited",
                message=(
                    "Gemini temporarily rate-limited the "
                    "fallback extraction request."
                ),
                provider=self.provider_name,
                retryable=True,
            )

        if (
            "timeout" in error_name
            or "timeout" in error_text
            or "deadline" in error_text
        ):
            return FallbackProviderError(
                code="provider_timeout",
                message=(
                    "Gemini fallback extraction timed out."
                ),
                provider=self.provider_name,
                retryable=True,
            )

        if any(
            status_code in error_text
            for status_code in (
                "500",
                "502",
                "503",
                "504",
            )
        ):
            return FallbackProviderError(
                code="provider_unavailable",
                message=(
                    "Gemini fallback is temporarily unavailable."
                ),
                provider=self.provider_name,
                retryable=True,
            )

        if (
            "400" in error_text
            or "invalid argument" in error_text
        ):
            return FallbackProviderError(
                code="provider_rejected",
                message=(
                    "Gemini rejected the fallback extraction "
                    "request."
                ),
                provider=self.provider_name,
                retryable=False,
            )

        if (
            "getaddrinfo" in error_text
            or "connecterror" in error_name
            or "name resolution" in error_text
            or "failed to establish a new connection" in error_text
        ):
            return FallbackProviderError(
                code="request_failed",
                message=(
                    "Gemini fallback could not reach the provider "
                    "because network or DNS resolution failed."
                ),
                provider=self.provider_name,
                retryable=True,
            )

        return FallbackProviderError(
            code="request_failed",
            message=(
                "Gemini fallback extraction failed."
            ),
            provider=self.provider_name,
            retryable=True,
        )