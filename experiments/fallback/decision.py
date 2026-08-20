from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from experiments.pipeline.statement_result_schema import (
    FinalStatementResult,
)


@dataclass(frozen=True)
class FallbackDecision:
    """
    Describe whether Recon should invoke the external extraction fallback.

    The deterministic Recon pipeline remains the primary extraction path.
    External extraction is used only when the local result shows evidence
    that transaction extraction itself may be unreliable.
    """

    use_fallback: bool
    reason: str
    signals: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "use_fallback": self.use_fallback,
            "reason": self.reason,
            "signals": list(self.signals),
        }


# Metadata-only warnings should never trigger an expensive external API call.
#
# A statement can still be financially usable even when optional metadata
# such as account type is missing.
NON_FALLBACK_WARNINGS = frozenset(
    {
        "account_type_missing",
        "account_holder_missing",
        "bank_name_missing",
        "branch_missing",
        "statement_period_missing",
        "currency_missing",
    }
)


def _reconciliation_value(
    result: FinalStatementResult,
    field_name: str,
    default: Any = None,
) -> Any:
    return result.reconciliation.get(
        field_name,
        default,
    )


def _significant_warnings(
    result: FinalStatementResult,
) -> list[str]:
    significant: list[str] = []

    for warning in result.warnings:
        warning_text = str(
            warning
        ).strip()

        if not warning_text:
            continue

        if warning_text in NON_FALLBACK_WARNINGS:
            continue

        significant.append(
            warning_text
        )

    return significant


def _is_strongly_reconciled(
    result: FinalStatementResult,
) -> bool:
    """
    Return True when the deterministic result has already been
    independently validated by Recon's accounting checks.

    A fully reconciled statement must not be replaced by an external
    extraction merely because the parser also emitted informational
    unmatched-detail or metadata-review warnings.

    This is the key safety rule:
        deterministic accounting proof outranks extraction-warning noise.
    """

    # Partial reconciliation is useful accounting evidence, but it is
    # not the "fully reconciled" state required to suppress fallback.
    if (
        result.reconciliation.get("status")
        != "reconciled"
    ):
        return False

    if not result.is_reconciled:
        return False

    transaction_count = len(
        result.transactions
    )

    if transaction_count <= 0:
        return False

    checked_balance_count = int(
        _reconciliation_value(
            result,
            "checked_balance_count",
            0,
        )
        or 0
    )

    mismatched_balance_count = int(
        _reconciliation_value(
            result,
            "mismatched_balance_count",
            0,
        )
        or 0
    )

    balance_difference = str(
        _reconciliation_value(
            result,
            "balance_difference",
            "",
        )
        or ""
    ).strip()

    # If Recon checked running balances, every checked balance must agree.
    if (
        checked_balance_count > 0
        and mismatched_balance_count != 0
    ):
        return False

    # A reconciled result should normally have zero statement-level
    # difference. Preserve compatibility with results that omit the field.
    if (
        balance_difference
        and balance_difference
        not in {
            "0",
            "0.0",
            "0.00",
            "-0",
            "-0.0",
            "-0.00",
        }
    ):
        return False

    return True


def evaluate_fallback_need(
    result: FinalStatementResult,
) -> FallbackDecision:
    """
    Decide whether deterministic extraction should be retried externally.

    This policy is intentionally conservative.

    API fallback is NOT triggered merely because:
        - processing_status is review_required
        - optional metadata is missing
        - the statement does not reconcile by itself
        - informational parser warnings exist on a statement that Recon
          has already fully reconciled

    Fallback is intended for evidence of extraction failure, not ordinary
    accounting review.
    """

    signals: list[str] = []

    transaction_count = len(
        result.transactions
    )

    if transaction_count == 0:
        signals.append(
            "no_transactions_extracted"
        )

        return FallbackDecision(
            use_fallback=True,
            reason=(
                "deterministic_extraction_produced_no_transactions"
            ),
            signals=tuple(
                signals
            ),
        )

    # Strong deterministic accounting validation takes precedence over
    # parser-level warning noise. This prevents a known-good reconciled
    # result from being replaced by a weaker external extraction.
    if _is_strongly_reconciled(
        result
    ):
        return FallbackDecision(
            use_fallback=False,
            reason=(
                "deterministic_result_is_fully_reconciled"
            ),
            signals=(),
        )

    checked_balance_count = int(
        _reconciliation_value(
            result,
            "checked_balance_count",
            0,
        )
        or 0
    )

    mismatched_balance_count = int(
        _reconciliation_value(
            result,
            "mismatched_balance_count",
            0,
        )
        or 0
    )

    if (
        checked_balance_count >= 3
        and mismatched_balance_count
        == checked_balance_count
    ):
        signals.append(
            "all_checked_running_balances_mismatch"
        )

    if (
        checked_balance_count >= 5
        and (
            mismatched_balance_count
            / checked_balance_count
        )
        >= 0.80
    ):
        signals.append(
            "high_running_balance_mismatch_ratio"
        )

    significant_warnings = (
        _significant_warnings(
            result
        )
    )

    extraction_warning_markers = (
        "transaction_parse",
        "transaction_structure",
        "unmatched_detail",
        "date_parse",
        "amount_parse",
        "invalid_transaction",
    )

    for warning in significant_warnings:
        warning_lower = warning.lower()

        if any(
            marker in warning_lower
            for marker
            in extraction_warning_markers
        ):
            signals.append(
                f"extraction_warning:{warning}"
            )

    if signals:
        return FallbackDecision(
            use_fallback=True,
            reason=(
                "deterministic_extraction_quality_is_low"
            ),
            signals=tuple(
                signals
            ),
        )

    return FallbackDecision(
        use_fallback=False,
        reason="deterministic_result_is_usable",
        signals=(),
    )