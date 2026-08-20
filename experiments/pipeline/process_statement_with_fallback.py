from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path
import re
import unicodedata
from typing import Any

from experiments.fallback.decision import (
    FallbackDecision,
    evaluate_fallback_need,
)
from experiments.fallback.provider import (
    FallbackExtractionRequest,
    FallbackProvider,
    validate_provider_result,
)
from experiments.metadata.extract_statement_metadata import (
    mask_account_number,
)
from experiments.pipeline.process_statement import (
    _collect_warnings,
    _determine_processing_status,
)
from experiments.pipeline.process_statement_auto import (
    process_statement_auto,
)
from experiments.pipeline.route_statement_extraction import (
    ExtractionRoutingDecision,
)
from experiments.pipeline.statement_result_schema import (
    DocumentInformation,
    FinalStatementResult,
)
from experiments.reconciliation.reconcile_statement import (
    reconcile_statement,
)


FALLBACK_EXTRACTION_METHOD = "multilingual_api_fallback"


@dataclass(frozen=True)
class StatementFallbackRoutingDecision:
    """
    Describe how Recon routed one statement through the deterministic
    pipeline and, when necessary, the multilingual API fallback.

    The deterministic routing decision is always preserved. Provider
    details are populated only when the external fallback is actually
    used.
    """

    deterministic_routing: ExtractionRoutingDecision
    fallback_decision: FallbackDecision
    fallback_enabled: bool
    fallback_used: bool

    provider: str | None = None
    provider_model: str | None = None

    detected_language: str | None = None
    detected_language_confidence: float | None = None
    provider_confidence: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "deterministic_routing": (
                self.deterministic_routing.as_dict()
            ),
            "fallback_decision": (
                self.fallback_decision.as_dict()
            ),
            "fallback_enabled": self.fallback_enabled,
            "fallback_used": self.fallback_used,
            "provider": self.provider,
            "provider_model": self.provider_model,
            "detected_language": self.detected_language,
            "detected_language_confidence": (
                self.detected_language_confidence
            ),
            "provider_confidence": self.provider_confidence,
        }


def _build_fallback_document(
    deterministic_result: FinalStatementResult,
) -> DocumentInformation:
    """
    Preserve the deterministic document identity while recording that
    the final transaction extraction came from the multilingual API
    fallback.
    """

    document = deterministic_result.document

    return DocumentInformation(
        document_id=document.document_id,
        statement_id=document.statement_id,
        account_id=document.account_id,
        source_path=document.source_path,
        page_count=document.page_count,
        extraction_method=FALLBACK_EXTRACTION_METHOD,
    )


def _fallback_metadata(
    *,
    metadata: dict[str, Any],
    provider: FallbackProvider,
    detected_language: str | None,
    detected_language_confidence: float | None,
    provider_confidence: float | None,
    provider_warnings: list[str],
) -> dict[str, Any]:
    """
    Normalize fallback-provider metadata before it becomes part of
    Recon's public statement result.

    Provider extraction may contain a raw account identifier internally,
    but Recon must never expose that identifier in returned metadata.

    The public contract is:

        account_number
            removed from fallback output

        masked_account_number
            contains only Recon's masked representation

        raw_value
            replaced with a redaction marker

    Provider provenance is retained separately.
    """

    enriched = dict(metadata)

    # --------------------------------------------------------
    # Account-number privacy normalization
    # --------------------------------------------------------
    #
    # Fallback providers are allowed to return the raw identifier
    # internally because they perform extraction. Before the provider
    # metadata becomes part of Recon's result, convert that candidate
    # into the same privacy-preserving representation used by the
    # deterministic metadata pipeline.
    # --------------------------------------------------------

    account_field = enriched.pop(
        "account_number",
        None,
    )

    if account_field is not None:
        raw_account: Any = None
        account_confidence: Any = None
        account_source: Any = FALLBACK_EXTRACTION_METHOD
        account_needs_review = True

        if isinstance(account_field, dict):
            raw_account = account_field.get("value")

            if raw_account is None:
                raw_account = account_field.get(
                    "raw_value"
                )

            account_confidence = account_field.get(
                "confidence"
            )
            account_source = account_field.get(
                "source",
                FALLBACK_EXTRACTION_METHOD,
            )
            account_needs_review = bool(
                account_field.get(
                    "needs_review",
                    True,
                )
            )
        else:
            raw_account = account_field

        raw_account_text = (
            str(raw_account).strip()
            if raw_account is not None
            else ""
        )

        masked_account: str | None = None

        if raw_account_text:
            try:
                masked_account = mask_account_number(
                    raw_account_text
                )
            except ValueError:
                masked_account = None

        if masked_account is not None:
            # Do not carry provider source text if that source object
            # itself may contain the raw identifier.
            safe_source: Any

            if isinstance(account_source, dict):
                safe_source = dict(account_source)

                line_text = safe_source.get(
                    "line_text"
                )

                if isinstance(line_text, str):
                    safe_source["line_text"] = (
                        line_text.replace(
                            raw_account_text,
                            masked_account,
                        )
                    )

                # Source words may contain fragments of an account
                # identifier. Replace them rather than attempting to
                # partially preserve sensitive text.
                if "words" in safe_source:
                    safe_source["words"] = [
                        {
                            "text": (
                                "[REDACTED_ACCOUNT_NUMBER]"
                            )
                        }
                    ]
            else:
                safe_source = account_source

            enriched["masked_account_number"] = {
                "value": masked_account,
                "confidence": account_confidence,
                "source": safe_source,
                "raw_value": (
                    "[REDACTED_ACCOUNT_NUMBER]"
                ),
                "needs_review": account_needs_review,
            }

        else:
            # Invalid/too-short provider account candidates must still
            # be removed from the public payload rather than returned
            # unmasked.
            enriched["masked_account_number"] = {
                "value": None,
                "confidence": (
                    account_confidence
                    if account_confidence is not None
                    else 0.0
                ),
                "source": None,
                "raw_value": None,
                "needs_review": True,
            }

    enriched["fallback_provider"] = (
        provider.provider_name
    )
    enriched["fallback_provider_model"] = (
        provider.model_name
    )
    enriched["fallback_detected_language"] = (
        detected_language
    )
    enriched[
        "fallback_detected_language_confidence"
    ] = detected_language_confidence
    enriched["fallback_provider_confidence"] = (
        provider_confidence
    )
    enriched["fallback_warnings"] = list(
        provider_warnings
    )

    return enriched


def _metadata_text_value(
    metadata: dict[str, Any],
    field_name: str,
) -> str | None:
    """Return one metadata value as clean text."""

    field = metadata.get(field_name)

    if isinstance(field, dict):
        value = field.get("value")

        if value is None:
            value = field.get("raw_value")
    else:
        value = field

    if value is None:
        return None

    text = str(value).strip()

    return text or None


def _infer_numeric_date_order(
    metadata: dict[str, Any],
    *,
    default: str,
) -> str:
    """
    Infer MDY or DMY from unambiguous statement-period dates.

    Examples:
        31/08/2026 -> DMY
        08/31/2026 -> MDY

    Ambiguous dates such as 01/08/2026 do not override the
    configured default.
    """

    evidence: set[str] = set()

    for field_name in (
        "statement_start_date",
        "statement_end_date",
    ):
        value = _metadata_text_value(
            metadata,
            field_name,
        )

        if value is None:
            continue

        match = re.fullmatch(
            r"\s*(\d{1,2})[./-](\d{1,2})[./-](\d{4})\s*",
            value,
        )

        if match is None:
            continue

        first = int(match.group(1))
        second = int(match.group(2))

        if first > 12 and second <= 12:
            evidence.add("DMY")

        elif second > 12 and first <= 12:
            evidence.add("MDY")

    if len(evidence) == 1:
        return next(iter(evidence))

    return default


def _grounding_text(value: Any) -> str:
    if value is None:
        return ""

    normalized = unicodedata.normalize(
        "NFKC",
        str(value),
    ).casefold()

    normalized = re.sub(
        r"[\W_]+",
        " ",
        normalized,
        flags=re.UNICODE,
    )

    return " ".join(
        normalized.split()
    )


def _grounding_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None

    text = unicodedata.normalize(
        "NFKC",
        str(value),
    ).strip()

    if not text:
        return None

    negative = (
        text.startswith("(")
        and text.endswith(")")
    )

    cleaned = re.sub(
        r"[^\d,.\-]",
        "",
        text,
    )

    if not cleaned:
        return None

    if "," in cleaned and "." not in cleaned:
        if (
            cleaned.count(",") == 1
            and len(cleaned.rsplit(",", 1)[1]) <= 2
        ):
            cleaned = cleaned.replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", "")

    try:
        parsed = Decimal(cleaned)
    except InvalidOperation:
        return None

    return -parsed if negative else parsed


def _transaction_page(
    transaction: dict[str, Any],
) -> int | None:
    source = transaction.get("source")

    if isinstance(source, dict):
        value = source.get("page_number")
    else:
        value = transaction.get("page_number")

    try:
        page = int(value)
    except (TypeError, ValueError):
        return None

    return page if page >= 1 else None


def _precise_source(
    transaction: dict[str, Any],
) -> dict[str, Any] | None:
    source = transaction.get("source")

    if not isinstance(source, dict):
        return None

    box = source.get("bounding_box")

    if not isinstance(box, dict):
        return None

    required = {
        "x0",
        "y0",
        "x1",
        "y1",
        "page_width",
        "page_height",
        "coordinate_origin",
    }

    if required - set(box):
        return None

    try:
        width = float(box["x1"]) - float(box["x0"])
        height = float(box["y1"]) - float(box["y0"])
        page_width = float(box["page_width"])
        page_height = float(box["page_height"])
    except (TypeError, ValueError):
        return None

    if (
        width <= 0
        or height <= 0
        or page_width <= 0
        or page_height <= 0
    ):
        return None

    area_ratio = (
        (width / page_width)
        * (height / page_height)
    )

    if area_ratio >= 0.85:
        return None

    return source


def _financial_values(
    transaction: dict[str, Any],
) -> set[Decimal]:
    values: set[Decimal] = set()

    for field_name in (
        "amount",
        "debit",
        "credit",
    ):
        parsed = _grounding_decimal(
            transaction.get(field_name)
        )

        if parsed is not None:
            values.add(abs(parsed))

    return values


def _grounding_score(
    fallback_transaction: dict[str, Any],
    deterministic_transaction: dict[str, Any],
) -> float | None:
    fallback_page = _transaction_page(
        fallback_transaction
    )
    deterministic_page = _transaction_page(
        deterministic_transaction
    )

    if (
        fallback_page is not None
        and deterministic_page is not None
        and fallback_page != deterministic_page
    ):
        return None

    source = _precise_source(
        deterministic_transaction
    )

    if source is None:
        return None

    fallback_financial = _financial_values(
        fallback_transaction
    )
    deterministic_financial = _financial_values(
        deterministic_transaction
    )

    financial_match = bool(
        fallback_financial
        and deterministic_financial
        and fallback_financial.intersection(
            deterministic_financial
        )
    )

    fallback_balance = _grounding_decimal(
        fallback_transaction.get("balance")
    )
    deterministic_balance = _grounding_decimal(
        deterministic_transaction.get("balance")
    )

    balance_match = (
        fallback_balance is not None
        and deterministic_balance is not None
        and fallback_balance == deterministic_balance
    )

    if not financial_match and not balance_match:
        return None

    score = 0.0

    if (
        fallback_page is not None
        and deterministic_page is not None
        and fallback_page == deterministic_page
    ):
        score += 0.15

    if financial_match:
        score += 0.30

    if balance_match:
        score += 0.25

    fallback_date = str(
        fallback_transaction.get(
            "transaction_date"
        )
        or ""
    ).strip()

    deterministic_date = str(
        deterministic_transaction.get(
            "transaction_date"
        )
        or ""
    ).strip()

    if (
        fallback_date
        and deterministic_date
        and fallback_date == deterministic_date
    ):
        score += 0.15

    fallback_type = str(
        fallback_transaction.get(
            "transaction_type"
        )
        or ""
    ).strip()

    deterministic_type = str(
        deterministic_transaction.get(
            "transaction_type"
        )
        or ""
    ).strip()

    if (
        fallback_type
        and deterministic_type
        and fallback_type == deterministic_type
    ):
        score += 0.05

    fallback_description = _grounding_text(
        fallback_transaction.get(
            "description"
        )
    )
    deterministic_description = _grounding_text(
        deterministic_transaction.get(
            "description"
        )
    )

    if (
        fallback_description
        and deterministic_description
    ):
        similarity = SequenceMatcher(
            None,
            fallback_description,
            deterministic_description,
        ).ratio()

        if similarity >= 0.92:
            score += 0.25
        elif similarity >= 0.75:
            score += 0.18
        elif similarity >= 0.55:
            score += 0.10

    return min(score, 1.0)


def _line_text_for_grounding(
    line: dict[str, Any],
) -> str:
    """Return normalized visible text from one local OCR line."""

    for key in (
        "text",
        "line_text",
        "source_text",
        "raw_text",
    ):
        value = line.get(key)

        if value is not None:
            text = str(value).strip()

            if text:
                return text

    words = line.get("words")

    if isinstance(words, list):
        parts = [
            str(word.get("text", "")).strip()
            for word in words
            if isinstance(word, dict)
            and str(word.get("text", "")).strip()
        ]

        if parts:
            return " ".join(parts)

    return ""


def _line_page_for_grounding(
    line: dict[str, Any],
) -> int | None:
    """Return a one-based OCR line page number when available."""

    value = line.get("page_number")

    try:
        page = int(value)
    except (TypeError, ValueError):
        return None

    return page if page >= 1 else None


def _precise_line_bounding_box(
    line: dict[str, Any],
) -> dict[str, float | str] | None:
    """
    Return trustworthy row geometry from one reconstructed OCR line.

    Full-page boxes are rejected so Recon never fabricates a transaction
    highlight from page-level provenance.
    """

    box = line.get("bounding_box")

    if not isinstance(box, dict):
        return None

    required = {
        "x0",
        "y0",
        "x1",
        "y1",
        "page_width",
        "page_height",
        "coordinate_origin",
    }

    if required - set(box):
        return None

    try:
        x0 = float(box["x0"])
        y0 = float(box["y0"])
        x1 = float(box["x1"])
        y1 = float(box["y1"])
        page_width = float(box["page_width"])
        page_height = float(box["page_height"])
    except (TypeError, ValueError):
        return None

    width = x1 - x0
    height = y1 - y0

    if (
        width <= 0
        or height <= 0
        or page_width <= 0
        or page_height <= 0
    ):
        return None

    area_ratio = (
        (width / page_width)
        * (height / page_height)
    )

    if area_ratio >= 0.85:
        return None

    return {
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "page_width": page_width,
        "page_height": page_height,
        "coordinate_origin": str(
            box["coordinate_origin"]
        ),
    }


def _reference_tokens(
    value: Any,
) -> set[str]:
    """
    Extract code-like identifiers such as RCN-01-2607-002.

    These are strong row-grounding anchors because they are typically unique
    inside a statement. The matcher is deliberately generic and does not know
    about any bank, country, language, or specific reference prefix.
    """

    if value is None:
        return set()

    text = unicodedata.normalize(
        "NFKC",
        str(value),
    )

    candidates = re.findall(
        r"[A-Za-z0-9][A-Za-z0-9/_-]{5,}",
        text,
    )

    tokens: set[str] = set()

    for candidate in candidates:
        if not any(char.isalpha() for char in candidate):
            continue

        if not any(char.isdigit() for char in candidate):
            continue

        compact = re.sub(
            r"[^A-Za-z0-9]",
            "",
            candidate,
        ).casefold()

        if len(compact) >= 6:
            tokens.add(compact)

    return tokens


def _text_word_tokens(
    value: Any,
) -> set[str]:
    """Return non-numeric lexical tokens used for description matching."""

    normalized = _grounding_text(value)

    if not normalized:
        return set()

    return {
        token
        for token in normalized.split()
        if len(token) >= 2
        and not token.isdigit()
    }


def _numeric_values_from_text(
    value: Any,
) -> set[Decimal]:
    """Extract Decimal-compatible number candidates from OCR line text."""

    if value is None:
        return set()

    text = unicodedata.normalize(
        "NFKC",
        str(value),
    )

    candidates = re.findall(
        r"(?<![\w])"
        r"[-+]?"
        r"(?:\d{1,3}(?:[ ,]\d{3})+|\d+)"
        r"(?:[.,]\d{1,2})?"
        r"(?![\w])",
        text,
    )

    values: set[Decimal] = set()

    for candidate in candidates:
        parsed = _grounding_decimal(
            candidate.replace(" ", "")
        )

        if parsed is not None:
            values.add(abs(parsed))

    return values


def _fallback_grounding_blob(
    transaction: dict[str, Any],
) -> str:
    """Combine fallback row text that may help identify its local OCR line."""

    source = transaction.get("source")

    source_text = ""

    if isinstance(source, dict):
        source_text = str(
            source.get("source_text")
            or source.get("raw_text")
            or ""
        ).strip()

    parts = [
        str(transaction.get("description") or "").strip(),
        str(transaction.get("raw_description") or "").strip(),
        source_text,
    ]

    return " ".join(
        part
        for part in parts
        if part
    )


def _date_matches_local_line(
    transaction: dict[str, Any],
    line_text: str,
) -> bool:
    """Match an exact provider raw date against local OCR text when possible."""

    candidates = [
        transaction.get("raw_date"),
    ]

    source = transaction.get("source")

    if isinstance(source, dict):
        source_text = str(
            source.get("source_text")
            or ""
        )

        date_match = re.search(
            r"\b\d{1,4}[./-]\d{1,2}[./-]\d{1,4}\b",
            source_text,
        )

        if date_match is not None:
            candidates.append(
                date_match.group(0)
            )

    normalized_line = _grounding_text(
        line_text
    )

    for candidate in candidates:
        if candidate is None:
            continue

        normalized_candidate = _grounding_text(
            candidate
        )

        if (
            normalized_candidate
            and normalized_candidate in normalized_line
        ):
            return True

    return False


def _local_line_grounding_score(
    fallback_transaction: dict[str, Any],
    line: dict[str, Any],
) -> float | None:
    """
    Score one reconstructed local OCR line as source evidence for a fallback row.

    A match requires trustworthy row geometry and strong row-specific evidence.
    This prevents a visually convenient but incorrect highlight from being
    created when Recon cannot identify the row safely.
    """

    box = _precise_line_bounding_box(
        line
    )

    if box is None:
        return None

    line_text = _line_text_for_grounding(
        line
    )

    if not line_text:
        return None

    fallback_page = _transaction_page(
        fallback_transaction
    )
    line_page = _line_page_for_grounding(
        line
    )

    if (
        fallback_page is not None
        and line_page is not None
        and fallback_page != line_page
    ):
        return None

    transaction_blob = _fallback_grounding_blob(
        fallback_transaction
    )

    transaction_references = _reference_tokens(
        transaction_blob
    )
    line_references = _reference_tokens(
        line_text
    )

    reference_match = bool(
        transaction_references
        and line_references
        and transaction_references.intersection(
            line_references
        )
    )

    line_numbers = _numeric_values_from_text(
        line_text
    )
    financial_values = _financial_values(
        fallback_transaction
    )

    financial_match = bool(
        financial_values
        and line_numbers
        and financial_values.intersection(
            line_numbers
        )
    )

    fallback_balance = _grounding_decimal(
        fallback_transaction.get("balance")
    )

    balance_match = (
        fallback_balance is not None
        and abs(fallback_balance) in line_numbers
    )

    description_text = (
        fallback_transaction.get("raw_description")
        or fallback_transaction.get("description")
        or ""
    )
    description_tokens = _text_word_tokens(
        description_text
    )
    line_tokens = _text_word_tokens(
        line_text
    )

    description_overlap = 0.0

    if description_tokens and line_tokens:
        description_overlap = (
            len(
                description_tokens.intersection(
                    line_tokens
                )
            )
            / len(description_tokens)
        )

    source = fallback_transaction.get("source")
    source_text = ""

    if isinstance(source, dict):
        source_text = str(
            source.get("source_text")
            or source.get("raw_text")
            or ""
        ).strip()

    source_similarity = 0.0

    if source_text:
        source_similarity = SequenceMatcher(
            None,
            _grounding_text(source_text),
            _grounding_text(line_text),
        ).ratio()

    date_match = _date_matches_local_line(
        fallback_transaction,
        line_text,
    )

    # Require a strong anchor before scoring. A page number or fuzzy text alone
    # is not enough to justify a precise transaction highlight.
    safely_anchored = (
        reference_match
        or (
            financial_match
            and balance_match
        )
        or (
            financial_match
            and description_overlap >= 0.75
            and (
                source_similarity >= 0.60
                or date_match
            )
        )
        or (
            balance_match
            and description_overlap >= 0.75
            and date_match
        )
    )

    if not safely_anchored:
        return None

    score = 0.0

    if (
        fallback_page is not None
        and line_page is not None
        and fallback_page == line_page
    ):
        score += 0.10

    if reference_match:
        score += 0.50

    if financial_match:
        score += 0.25

    if balance_match:
        score += 0.25

    if description_overlap >= 0.90:
        score += 0.20
    elif description_overlap >= 0.75:
        score += 0.15
    elif description_overlap >= 0.55:
        score += 0.08

    if source_similarity >= 0.90:
        score += 0.15
    elif source_similarity >= 0.75:
        score += 0.10
    elif source_similarity >= 0.60:
        score += 0.05

    if date_match:
        score += 0.10

    return min(score, 1.0)


def _apply_grounded_source_confidence(
    transaction: dict[str, Any],
    source: dict[str, Any],
    *,
    grounding_score: float,
) -> None:
    """
    Promote source confidence after Recon has established a precise,
    row-level grounding match.

    Fallback rows are normalized before the supplementary grounding
    pass. Their original source confidence can therefore be the legacy
    0.5 default, which creates ``transaction_source_low_confidence``.
    A grounding match is accepted only above the stricter grounding
    threshold, so that match is new source evidence and may safely
    replace the stale default.

    Only the source-confidence warning is reconsidered here. Any other
    review or validation warning is preserved.
    """

    bounded_score = max(
        0.0,
        min(float(grounding_score), 1.0),
    )

    existing_confidence = source.get(
        "confidence"
    )

    try:
        existing_value = float(
            existing_confidence
        )
    except (TypeError, ValueError):
        existing_value = 0.0

    source["confidence"] = round(
        max(existing_value, bounded_score),
        4,
    )

    warnings = transaction.get(
        "warnings"
    )

    if not isinstance(warnings, list):
        return

    had_source_warning = (
        "transaction_source_low_confidence"
        in warnings
    )

    if not had_source_warning:
        return

    remaining_warnings = [
        warning
        for warning in warnings
        if warning
        != "transaction_source_low_confidence"
    ]

    transaction["warnings"] = (
        remaining_warnings
    )

    # Be deliberately conservative: promote the row to valid only
    # when low source confidence was its sole review warning.
    if (
        not remaining_warnings
        and transaction.get("status")
        == "review_required"
    ):
        transaction["status"] = "valid"


def _ground_fallback_sources_from_local_lines(
    fallback_transactions: list[dict[str, Any]],
    local_lines: list[dict[str, Any]],
    *,
    minimum_score: float = 0.70,
    minimum_margin: float = 0.12,
) -> tuple[list[dict[str, Any]], int]:
    """Ground still-unmatched fallback transactions to precise local OCR rows."""

    grounded: list[dict[str, Any]] = []
    grounded_count = 0

    for fallback_transaction in fallback_transactions:
        updated = dict(
            fallback_transaction
        )

        # Preserve a precise source already recovered from deterministic
        # transaction matching. Local OCR line matching is only a second pass.
        if _precise_source(updated) is not None:
            grounded.append(updated)
            continue

        source = updated.get("source")

        if isinstance(source, dict):
            source_copy = dict(source)
        else:
            source_copy = {}

        candidates: list[
            tuple[float, dict[str, Any]]
        ] = []

        for line in local_lines:
            score = _local_line_grounding_score(
                updated,
                line,
            )

            if score is None:
                continue

            candidates.append(
                (
                    score,
                    line,
                )
            )

        candidates.sort(
            key=lambda item: item[0],
            reverse=True,
        )

        matched_line: dict[str, Any] | None = None
        matched_score: float | None = None

        if candidates:
            best_score, best_line = candidates[0]
            second_score = (
                candidates[1][0]
                if len(candidates) > 1
                else 0.0
            )

            if (
                best_score >= minimum_score
                and (
                    len(candidates) == 1
                    or best_score - second_score
                    >= minimum_margin
                )
            ):
                matched_line = best_line
                matched_score = best_score

        if matched_line is not None:
            box = _precise_line_bounding_box(
                matched_line
            )

            if box is not None:
                source_copy["bounding_box"] = box

                line_page = _line_page_for_grounding(
                    matched_line
                )

                if line_page is not None:
                    source_copy["page_number"] = (
                        line_page
                    )

                local_text = _line_text_for_grounding(
                    matched_line
                )

                if local_text:
                    source_copy["source_text"] = (
                        local_text
                    )

                source_copy["extraction_method"] = (
                    FALLBACK_EXTRACTION_METHOD
                )

                if matched_score is not None:
                    _apply_grounded_source_confidence(
                        updated,
                        source_copy,
                        grounding_score=matched_score,
                    )

                updated["source"] = source_copy
                grounded_count += 1

        grounded.append(updated)

    return grounded, grounded_count


def _ungrounded_source_pages(
    transactions: list[dict[str, Any]],
) -> list[int] | None:
    """Return known pages needed for local OCR grounding, or None for all pages."""

    pages: set[int] = set()
    has_unknown_page = False

    for transaction in transactions:
        if _precise_source(transaction) is not None:
            continue

        page = _transaction_page(
            transaction
        )

        if page is None:
            has_unknown_page = True
        else:
            pages.add(page)

    if has_unknown_page or not pages:
        return None

    return sorted(pages)


def _extract_local_grounding_lines(
    statement_path: Path,
    *,
    page_numbers: list[int] | None,
    dpi: int,
    language: str,
    page_segmentation_mode: int,
    minimum_ocr_confidence: float,
    currency: str | None,
) -> list[dict[str, Any]]:
    """
    Re-run only the local OCR evidence layer needed for fallback row grounding.

    This is intentionally best-effort. Extraction/reconciliation has already
    succeeded through the fallback provider, so a local grounding failure must
    never turn a valid statement result into a processing failure.
    """

    try:
        suffix = statement_path.suffix.lower()

        if suffix == ".pdf":
            from experiments.ocr.extract_scanned_pdf import (
                extract_scanned_pdf,
            )

            extraction = extract_scanned_pdf(
                statement_path,
                page_numbers=page_numbers,
                dpi=dpi,
                language=language,
                page_segmentation_mode=(
                    page_segmentation_mode
                ),
                minimum_ocr_confidence=(
                    minimum_ocr_confidence
                ),
                currency=currency,
            )

        elif suffix in {
            ".png",
            ".jpg",
            ".jpeg",
            ".tif",
            ".tiff",
        }:
            from experiments.ocr.extract_scanned_pdf import (
                extract_statement_image,
            )

            extraction = extract_statement_image(
                statement_path,
                dpi=dpi,
                language=language,
                page_segmentation_mode=(
                    page_segmentation_mode
                ),
                minimum_ocr_confidence=(
                    minimum_ocr_confidence
                ),
                currency=currency,
            )

        else:
            return []

    except Exception:
        # Source grounding is supplementary evidence. Never replace a valid
        # fallback result with a failure merely because local OCR could not be
        # rerun for coordinates.
        return []

    return [
        dict(line)
        for line in extraction.lines
        if isinstance(line, dict)
        and _precise_line_bounding_box(line)
        is not None
        and _line_text_for_grounding(line)
    ]


def _ground_fallback_transaction_sources(
    fallback_transactions: list[dict[str, Any]],
    deterministic_transactions: list[dict[str, Any]],
    *,
    minimum_score: float = 0.72,
    minimum_margin: float = 0.10,
) -> tuple[list[dict[str, Any]], int]:
    grounded: list[dict[str, Any]] = []
    grounded_count = 0

    for fallback_transaction in fallback_transactions:
        updated = dict(
            fallback_transaction
        )

        fallback_source = updated.get(
            "source"
        )

        if isinstance(fallback_source, dict):
            source_copy = dict(
                fallback_source
            )
        else:
            source_copy = {}

        candidates: list[
            tuple[float, dict[str, Any]]
        ] = []

        for deterministic_transaction in deterministic_transactions:
            score = _grounding_score(
                updated,
                deterministic_transaction,
            )

            if score is None:
                continue

            candidates.append(
                (
                    score,
                    deterministic_transaction,
                )
            )

        candidates.sort(
            key=lambda item: item[0],
            reverse=True,
        )

        matched_source: dict[str, Any] | None = None
        matched_score: float | None = None

        if candidates:
            best_score, best_transaction = (
                candidates[0]
            )

            second_score = (
                candidates[1][0]
                if len(candidates) > 1
                else 0.0
            )

            if (
                best_score >= minimum_score
                and (
                    len(candidates) == 1
                    or best_score - second_score
                    >= minimum_margin
                )
            ):
                matched_source = _precise_source(
                    best_transaction
                )

                if matched_source is not None:
                    matched_score = best_score

        if matched_source is not None:
            source_copy["bounding_box"] = dict(
                matched_source["bounding_box"]
            )

            local_text = str(
                matched_source.get(
                    "source_text"
                )
                or ""
            ).strip()

            if local_text:
                source_copy["source_text"] = (
                    local_text
                )

            source_copy["extraction_method"] = (
                FALLBACK_EXTRACTION_METHOD
            )

            if matched_score is not None:
                _apply_grounded_source_confidence(
                    updated,
                    source_copy,
                    grounding_score=matched_score,
                )

            updated["source"] = source_copy
            grounded_count += 1
        else:
            source_copy["bounding_box"] = None
            source_copy["extraction_method"] = (
                FALLBACK_EXTRACTION_METHOD
            )
            updated["source"] = source_copy

        grounded.append(updated)

    return grounded, grounded_count


def process_statement_with_fallback(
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
    pipeline_version: str = "0.7.0",
    enable_fallback: bool = True,
    language_hint: str | None = None,
    fallback_provider: FallbackProvider | None = None,
) -> tuple[
    FinalStatementResult,
    StatementFallbackRoutingDecision,
]:
    """
    Process a statement deterministically first and use a multilingual
    extraction provider only when Recon's fallback policy says the
    deterministic result is inadequate.

    Accounting authority remains inside Recon:
        1. deterministic extraction runs first;
        2. fallback policy evaluates extraction quality;
        3. provider performs extraction only when required;
        4. provider rows are normalized by Recon;
        5. Recon performs consolidation and reconciliation;
        6. Recon determines the final processing status.

    This initial orchestrator intentionally handles the case where the
    deterministic pipeline returns a result that is low quality. Hard
    deterministic extraction exceptions remain handled by the existing
    safe wrapper until the exception-routing phase is added.
    """

    statement_path = Path(
        pdf_path
    ).expanduser().resolve()

    deterministic_result, deterministic_routing = (
        process_statement_auto(
            statement_path,
            currency=currency,
            statement_year=statement_year,
            tenant_id=tenant_id,
            dpi=dpi,
            language=language,
            date_order=date_order,
            page_segmentation_mode=page_segmentation_mode,
            minimum_ocr_confidence=minimum_ocr_confidence,
            pipeline_version=pipeline_version,
        )
    )

    fallback_decision = evaluate_fallback_need(
        deterministic_result
    )

    if (
        not enable_fallback
        or not fallback_decision.use_fallback
    ):
        routing = StatementFallbackRoutingDecision(
            deterministic_routing=deterministic_routing,
            fallback_decision=fallback_decision,
            fallback_enabled=enable_fallback,
            fallback_used=False,
        )

        return deterministic_result, routing

    provider: FallbackProvider

    if fallback_provider is None:
        # Lazy import:
        # google-genai is loaded only when the real Gemini fallback
        # is actually required. Mocked tests and successful
        # deterministic runs therefore do not import the SDK.
        from experiments.fallback.gemini_provider import (
            GeminiFallbackProvider,
        )

        provider = GeminiFallbackProvider()
    else:
        provider = fallback_provider

    request = FallbackExtractionRequest(
        statement_path=statement_path,
        currency=currency,
        statement_year=statement_year,
        date_order=date_order,
        language_hint=language_hint,
    )

    provider_result = provider.extract_statement(
        request
    )

    validate_provider_result(
    provider,
    provider_result,
)

    effective_date_order = _infer_numeric_date_order(
    provider_result.metadata,
    default=date_order,
)

    metadata = _fallback_metadata(
    metadata=provider_result.metadata,
    provider=provider,
    detected_language=provider_result.detected_language,
    detected_language_confidence=(
        provider_result.detected_language_confidence
    ),
    provider_confidence=(
        provider_result.provider_confidence
    ),
    provider_warnings=provider_result.warnings,
)

    metadata["fallback_date_order"] = (
    effective_date_order
)

    metadata["fallback_date_order_inferred"] = (
    effective_date_order != date_order
)

    reconciliation_result = reconcile_statement(
       provider_result.recon_transaction_records(),
       metadata,
       statement_year=statement_year,
        extraction_method=FALLBACK_EXTRACTION_METHOD,
       date_order=effective_date_order,
)

    normalized_transactions = reconciliation_result[
        "transactions"
    ]

    normalized_transactions, deterministic_grounded_count = (
        _ground_fallback_transaction_sources(
            normalized_transactions,
            deterministic_result.transactions,
        )
    )

    local_ocr_grounded_count = 0

    if (
        deterministic_grounded_count
        < len(normalized_transactions)
    ):
        local_lines = _extract_local_grounding_lines(
            statement_path,
            page_numbers=_ungrounded_source_pages(
                normalized_transactions
            ),
            dpi=dpi,
            language=language,
            page_segmentation_mode=(
                page_segmentation_mode
            ),
            minimum_ocr_confidence=(
                minimum_ocr_confidence
            ),
            currency=currency,
        )

        if local_lines:
            (
                normalized_transactions,
                local_ocr_grounded_count,
            ) = _ground_fallback_sources_from_local_lines(
                normalized_transactions,
                local_lines,
            )

    grounded_count = (
        deterministic_grounded_count
        + local_ocr_grounded_count
    )

    reconciliation_result["transactions"] = (
        normalized_transactions
    )

    metadata[
        "fallback_grounded_transaction_count"
    ] = grounded_count
    metadata[
        "fallback_deterministic_grounded_transaction_count"
    ] = deterministic_grounded_count
    metadata[
        "fallback_local_ocr_grounded_transaction_count"
    ] = local_ocr_grounded_count
    metadata[
        "fallback_ungrounded_transaction_count"
    ] = (
        len(normalized_transactions)
        - grounded_count
    )

    if not normalized_transactions:
        raise ValueError(
            "Multilingual API fallback produced no usable "
            "transactions after Recon normalization."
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

    result = FinalStatementResult(
        document=_build_fallback_document(
            deterministic_result
        ),
        metadata=metadata,
        transactions=normalized_transactions,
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

    routing = StatementFallbackRoutingDecision(
        deterministic_routing=deterministic_routing,
        fallback_decision=fallback_decision,
        fallback_enabled=True,
        fallback_used=True,
        provider=provider_result.provider,
        provider_model=provider_result.provider_model,
        detected_language=(
            provider_result.detected_language
        ),
        detected_language_confidence=(
            provider_result.detected_language_confidence
        ),
        provider_confidence=(
            provider_result.provider_confidence
        ),
    )

    return result, routing