from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from evaluation.tools.field_comparison import FieldComparison


@dataclass(frozen=True)
class FieldMetric:
    field_name: str
    total: int
    matched: int
    accuracy: float


@dataclass(frozen=True)
class EvaluationSummary:
    total_comparisons: int
    total_matches: int
    overall_accuracy: float
    field_metrics: tuple[FieldMetric, ...]


def calculate_field_metrics(
    comparisons: Iterable[FieldComparison],
) -> EvaluationSummary:
    comparison_list = list(comparisons)

    grouped: dict[str, list[FieldComparison]] = {}

    for comparison in comparison_list:
        grouped.setdefault(
            comparison.field_name,
            [],
        ).append(comparison)

    field_metrics: list[FieldMetric] = []

    for field_name in sorted(grouped):
        field_comparisons = grouped[field_name]
        total = len(field_comparisons)
        matched = sum(
            comparison.matched
            for comparison in field_comparisons
        )

        field_metrics.append(
            FieldMetric(
                field_name=field_name,
                total=total,
                matched=matched,
                accuracy=matched / total if total else 0.0,
            )
        )

    total_comparisons = len(comparison_list)
    total_matches = sum(
        comparison.matched
        for comparison in comparison_list
    )

    return EvaluationSummary(
        total_comparisons=total_comparisons,
        total_matches=total_matches,
        overall_accuracy=(
            total_matches / total_comparisons
            if total_comparisons
            else 0.0
        ),
        field_metrics=tuple(field_metrics),
    )
