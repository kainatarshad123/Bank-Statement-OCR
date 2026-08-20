from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.fallback.gemini_provider import GeminiFallbackProvider
from experiments.fallback.provider import (
    FallbackExtractionRequest,
    FallbackProviderError,
)
from experiments.reconciliation.reconcile_statement import reconcile_statement


BASE_DIR = Path("validation_pdfs/api_fallback_new_languages/pdfs")

EXPECTED_TRANSACTION_COUNT = 6
EXPECTED_OPENING_BALANCE = "10000.00"
EXPECTED_CLOSING_BALANCE = "12000.00"
EXPECTED_DIFFERENCE = "0.00"

# These indicate that the live provider could not be fairly evaluated.
# They are infrastructure/provider-state outcomes, not extraction-quality failures.
INCONCLUSIVE_PROVIDER_CODES = {
    "rate_limited",
    "timeout",
    "request_timeout",
    "provider_timeout",
    "service_unavailable",
    "provider_unavailable",
    "temporarily_unavailable",
}


@dataclass(frozen=True)
class LanguageCase:
    code: str
    name: str
    currency: str
    filename: str


CASES = (
    LanguageCase("hi", "Hindi", "INR", "hi_hindi_scanned_statement.pdf"),
    LanguageCase("th", "Thai", "THB", "th_thai_scanned_statement.pdf"),
    LanguageCase("he", "Hebrew", "ILS", "he_hebrew_scanned_statement.pdf"),
    LanguageCase("el", "Greek", "EUR", "el_greek_scanned_statement.pdf"),
    LanguageCase("tr", "Turkish", "TRY", "tr_turkish_scanned_statement.pdf"),
    LanguageCase("vi", "Vietnamese", "VND", "vi_vietnamese_scanned_statement.pdf"),
    LanguageCase("pl", "Polish", "PLN", "pl_polish_scanned_statement.pdf"),
    LanguageCase("id", "Indonesian", "IDR", "id_indonesian_scanned_statement.pdf"),
)


def _selected_cases(
    requested: Iterable[str] | None,
) -> list[LanguageCase]:
    if not requested:
        return list(CASES)

    wanted = {
        item.strip().lower()
        for item in requested
        if item.strip()
    }

    selected = [
        case
        for case in CASES
        if case.code.lower() in wanted
        or case.name.lower() in wanted
    ]

    accepted = {
        value
        for case in selected
        for value in (case.code.lower(), case.name.lower())
    }
    missing = wanted - accepted

    if missing:
        raise ValueError(
            "Unknown language selection: "
            + ", ".join(sorted(missing))
        )

    return selected


def _provider_status(error: FallbackProviderError) -> str:
    code = str(error.code).strip().lower()

    if code in INCONCLUSIVE_PROVIDER_CODES:
        return "INCONCLUSIVE"

    # Be conservative with provider wording so transient provider-state
    # outcomes are not misreported as language/extraction failures.
    transient_markers = (
        "rate_limit",
        "timeout",
        "temporar",
        "unavailable",
    )

    if any(marker in code for marker in transient_markers):
        return "INCONCLUSIVE"

    return "FAIL"


def _empty_result(
    case: LanguageCase,
    *,
    status: str,
    reason: str,
) -> dict[str, object]:
    return {
        "language": case.name,
        "status": status,
        "reason": reason,
        "detected_language": None,
        "language_confidence": None,
        "gemini_txns": None,
        "recon_txns": None,
        "matched": None,
        "mismatched": None,
        "difference": None,
        "provider_warnings": [],
        "recon_warnings": [],
    }


def _evaluate_case(
    provider: GeminiFallbackProvider,
    case: LanguageCase,
) -> dict[str, object]:
    path = BASE_DIR / case.filename

    if not path.exists():
        return _empty_result(
            case,
            status="FAIL",
            reason="file_missing",
        )

    try:
        extracted = provider.extract_statement(
            FallbackExtractionRequest(
                statement_path=path,
                currency=case.currency,
                statement_year=2026,
                date_order="DMY",
            )
        )

        reconciled = reconcile_statement(
            extracted.recon_transaction_records(),
            extracted.metadata,
            statement_year=2026,
            extraction_method="multilingual_api_fallback",
            date_order="DMY",
        )

    except FallbackProviderError as error:
        return _empty_result(
            case,
            status=_provider_status(error),
            reason=f"provider:{error.code}",
        )

    except Exception as error:
        return _empty_result(
            case,
            status="FAIL",
            reason=type(error).__name__,
        )

    reconciliation = reconciled["reconciliation"]

    checks = {
        "gemini_transaction_count": (
            extracted.transaction_count
            == EXPECTED_TRANSACTION_COUNT
        ),
        "recon_transaction_count": (
            len(reconciled["transactions"])
            == EXPECTED_TRANSACTION_COUNT
        ),
        "opening_balance": (
            reconciliation.get("opening_balance")
            == EXPECTED_OPENING_BALANCE
        ),
        "closing_balance": (
            reconciliation.get("closing_balance")
            == EXPECTED_CLOSING_BALANCE
        ),
        "calculated_closing_balance": (
            reconciliation.get("calculated_closing_balance")
            == EXPECTED_CLOSING_BALANCE
        ),
        "balance_difference": (
            reconciliation.get("balance_difference")
            == EXPECTED_DIFFERENCE
        ),
        "checked_balance_count": (
            reconciliation.get("checked_balance_count")
            == EXPECTED_TRANSACTION_COUNT
        ),
        "matched_balance_count": (
            reconciliation.get("matched_balance_count")
            == EXPECTED_TRANSACTION_COUNT
        ),
        "mismatched_balance_count": (
            reconciliation.get("mismatched_balance_count") == 0
        ),
        "reconciliation_status": (
            reconciliation.get("status") == "reconciled"
        ),
    }

    failed_checks = [
        name
        for name, passed in checks.items()
        if not passed
    ]

    return {
        "language": case.name,
        "status": (
            "PASS"
            if not failed_checks
            else "FAIL"
        ),
        "reason": (
            ""
            if not failed_checks
            else ",".join(failed_checks)
        ),
        "detected_language": extracted.detected_language,
        "language_confidence": (
            extracted.detected_language_confidence
        ),
        "gemini_txns": extracted.transaction_count,
        "recon_txns": len(reconciled["transactions"]),
        "matched": reconciliation.get(
            "matched_balance_count"
        ),
        "mismatched": reconciliation.get(
            "mismatched_balance_count"
        ),
        "difference": reconciliation.get(
            "balance_difference"
        ),
        "provider_warnings": list(extracted.warnings),
        "recon_warnings": list(reconciled["warnings"]),
    }


def _display_value(
    result: dict[str, object],
    key: str,
) -> str:
    value = result.get(key)
    return "-" if value is None else str(value)


def _print_results(
    results: list[dict[str, object]],
) -> None:
    print()
    print(
        "LANGUAGE     DETECTED   GEMINI  RECON  "
        "MATCHED  MISMATCH  DIFF       RESULT"
    )
    print("-" * 88)

    for result in results:
        print(
            f"{str(result['language']):12}"
            f"{_display_value(result, 'detected_language'):11}"
            f"{_display_value(result, 'gemini_txns'):8}"
            f"{_display_value(result, 'recon_txns'):7}"
            f"{_display_value(result, 'matched'):9}"
            f"{_display_value(result, 'mismatched'):10}"
            f"{_display_value(result, 'difference'):11}"
            f"{str(result['status'])}"
        )

        if result["status"] != "PASS":
            print(f"  reason: {result['reason']}")

    passed = sum(
        1
        for result in results
        if result["status"] == "PASS"
    )
    failed = sum(
        1
        for result in results
        if result["status"] == "FAIL"
    )
    inconclusive = sum(
        1
        for result in results
        if result["status"] == "INCONCLUSIVE"
    )

    print()
    print(
        f"SUMMARY: {passed} passed, "
        f"{failed} failed, "
        f"{inconclusive} inconclusive, "
        f"{len(results)} total"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run live Gemini multilingual fallback validation "
            "against synthetic scanned statements."
        )
    )
    parser.add_argument(
        "languages",
        nargs="*",
        help=(
            "Optional language codes or names. "
            "Example: th hi Hebrew"
        ),
    )

    args = parser.parse_args()

    try:
        cases = _selected_cases(args.languages)
    except ValueError as error:
        print(f"ERROR: {error}")
        return 2

    provider = GeminiFallbackProvider()

    results = [
        _evaluate_case(provider, case)
        for case in cases
    ]

    _print_results(results)

    if any(
        result["status"] == "FAIL"
        for result in results
    ):
        return 1

    if any(
        result["status"] == "INCONCLUSIVE"
        for result in results
    ):
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
