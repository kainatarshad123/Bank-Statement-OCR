from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any, Literal


ReconciliationStatus = Literal[
    "reconciled",
    "review_required",
    "not_reconciled",
]

VerificationScope = Literal[
    "full",
    "partial",
    "none",
]

BalanceCheckStatus = Literal[
    "matched",
    "mismatched",
    "not_checked",
]


@dataclass(frozen=True)
class TransactionBalanceCheck:
    """
    Store the running-balance validation result for one transaction.
    """

    transaction_index: int
    expected_balance: Decimal | None
    reported_balance: Decimal | None
    difference: Decimal | None
    status: BalanceCheckStatus
    warning: str | None = None

    def __post_init__(self) -> None:
        if self.transaction_index < 1:
            raise ValueError(
                "transaction_index must be at least 1."
            )

        if self.status not in {
            "matched",
            "mismatched",
            "not_checked",
        }:
            raise ValueError(
                "status must be matched, mismatched, or not_checked."
            )

        if (
            self.status == "mismatched"
            and self.warning is None
        ):
            raise ValueError(
                "Mismatched balance checks must include a warning."
            )

    def as_dict(self) -> dict[str, Any]:
        return {
            "transaction_index": self.transaction_index,
            "expected_balance": self._decimal_to_string(
                self.expected_balance
            ),
            "reported_balance": self._decimal_to_string(
                self.reported_balance
            ),
            "difference": self._decimal_to_string(
                self.difference
            ),
            "status": self.status,
            "warning": self.warning,
        }

    @staticmethod
    def _decimal_to_string(
        value: Decimal | None,
    ) -> str | None:
        if value is None:
            return None

        return format(value, "f")


@dataclass
class StatementReconciliation:
    """
    Canonical statement-level reconciliation result.

    This structure records statement balances, calculated transaction totals,
    transaction-level balance checks, and the final reconciliation status.
    """

    opening_balance: Decimal | None
    closing_balance: Decimal | None
    calculated_closing_balance: Decimal | None

    total_debits: Decimal
    total_credits: Decimal
    balance_difference: Decimal | None

    transaction_count: int
    checked_balance_count: int
    matched_balance_count: int
    mismatched_balance_count: int

    status: ReconciliationStatus
    currency: str | None = None

    balance_checks: list[TransactionBalanceCheck] = field(
        default_factory=list
    )
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.transaction_count < 0:
            raise ValueError(
                "transaction_count cannot be negative."
            )

        count_fields = {
            "checked_balance_count": self.checked_balance_count,
            "matched_balance_count": self.matched_balance_count,
            "mismatched_balance_count": self.mismatched_balance_count,
        }

        for field_name, value in count_fields.items():
            if value < 0:
                raise ValueError(
                    f"{field_name} cannot be negative."
                )

        if self.checked_balance_count > self.transaction_count:
            raise ValueError(
                "checked_balance_count cannot exceed transaction_count."
            )

        if (
            self.matched_balance_count
            + self.mismatched_balance_count
            > self.checked_balance_count
        ):
            raise ValueError(
                "Matched and mismatched counts cannot exceed "
                "checked_balance_count."
            )

        if self.status not in {
            "reconciled",
            "review_required",
            "not_reconciled",
        }:
            raise ValueError(
                "status must be reconciled, review_required, "
                "or not_reconciled."
            )

        if (
            self.status == "not_reconciled"
            and not self.warnings
        ):
            raise ValueError(
                "A not_reconciled result must include a warning."
            )

    @property
    def verification_scope(self) -> VerificationScope:
        """
        Describe how completely Recon could verify the statement.

        full:
            The statement-level opening/closing equation was available
            and transaction totals were complete enough to evaluate it.

        partial:
            Statement-level verification was incomplete, but one or more
            running-balance relationships were checkable.

        none:
            No usable statement-level equation or running-balance check
            was available.
        """

        blocking_full_scope_warnings = {
            "multiple_transaction_currencies_detected",
            "statement_currency_does_not_match_transactions",
        }

        has_incomplete_amount = any(
            warning.startswith(
                "transaction_amount_missing_"
            )
            for warning in self.warnings
        )

        has_currency_conflict = any(
            warning in blocking_full_scope_warnings
            for warning in self.warnings
        )

        if (
            self.balance_difference is not None
            and not has_incomplete_amount
            and not has_currency_conflict
        ):
            return "full"

        if self.checked_balance_count > 0:
            return "partial"

        return "none"

    @property
    def is_reconciled(self) -> bool:
        """
        Return whether available accounting evidence supports consistency.

        review_required does not automatically mean unreconciled.

        Partial reconciliation is accepted only when:
        - at least one running balance was actually checked,
        - every checked balance matched,
        - no checked balance mismatched, and
        - the only reconciliation warnings are missing statement-boundary
          evidence that does not contradict the checked running balances.

        Extraction gaps such as missing transaction amounts, missing
        reported balances, currency conflicts, or arithmetic mismatches
        never count as positive partial reconciliation.
        """

        if self.status == "reconciled":
            return True

        if self.status == "not_reconciled":
            return False

        if self.checked_balance_count <= 0:
            return False

        if self.mismatched_balance_count != 0:
            return False

        if (
            self.matched_balance_count
            != self.checked_balance_count
        ):
            return False

        allowed_partial_warnings = {
            "opening_balance_missing",
            "closing_balance_missing",
            "previous_balance_unavailable_at_index_1",
        }

        if not self.warnings:
            return False

        return all(
            warning in allowed_partial_warnings
            for warning in self.warnings
        )

    @property
    def has_balance_mismatches(self) -> bool:
        return self.mismatched_balance_count > 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "opening_balance": self._decimal_to_string(
                self.opening_balance
            ),
            "closing_balance": self._decimal_to_string(
                self.closing_balance
            ),
            "calculated_closing_balance": self._decimal_to_string(
                self.calculated_closing_balance
            ),
            "total_debits": self._decimal_to_string(
                self.total_debits
            ),
            "total_credits": self._decimal_to_string(
                self.total_credits
            ),
            "balance_difference": self._decimal_to_string(
                self.balance_difference
            ),
            "transaction_count": self.transaction_count,
            "checked_balance_count": self.checked_balance_count,
            "matched_balance_count": self.matched_balance_count,
            "mismatched_balance_count": self.mismatched_balance_count,
            "status": self.status,
            "verification_scope": self.verification_scope,
            "is_reconciled": self.is_reconciled,
            "has_balance_mismatches": (
                self.has_balance_mismatches
            ),
            "currency": self.currency,
            "balance_checks": [
                check.as_dict()
                for check in self.balance_checks
            ],
            "warnings": list(self.warnings),
        }

    @staticmethod
    def _decimal_to_string(
        value: Decimal | None,
    ) -> str | None:
        if value is None:
            return None

        return format(value, "f")