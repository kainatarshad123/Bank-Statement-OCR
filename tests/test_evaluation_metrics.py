from __future__ import annotations

from evaluation_tools.evaluation_metrics import calculate_field_metrics
from evaluation_tools.field_comparison import FieldComparison


def build_comparison(
    field_name: str,
    matched: bool,
) -> FieldComparison:
    return FieldComparison(
        field_name=field_name,
        expected="expected",
        actual="actual",
        matched=matched,
        score=1.0 if matched else 0.0,
        reason="test",
    )


def test_calculate_field_metrics() -> None:
    comparisons = [
        build_comparison("date", True),
        build_comparison("date", False),
        build_comparison("amount", True),
        build_comparison("amount", True),
    ]

    summary = calculate_field_metrics(comparisons)

    assert summary.total_comparisons == 4
    assert summary.total_matches == 3
    assert summary.overall_accuracy == 0.75

    metrics = {
        metric.field_name: metric
        for metric in summary.field_metrics
    }

    assert metrics["date"].total == 2
    assert metrics["date"].matched == 1
    assert metrics["date"].accuracy == 0.5

    assert metrics["amount"].total == 2
    assert metrics["amount"].matched == 2
    assert metrics["amount"].accuracy == 1.0


def test_empty_comparisons_return_zero_accuracy() -> None:
    summary = calculate_field_metrics([])

    assert summary.total_comparisons == 0
    assert summary.total_matches == 0
    assert summary.overall_accuracy == 0.0
    assert summary.field_metrics == ()
