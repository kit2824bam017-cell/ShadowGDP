from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TemporalCoverageSummary:
    total_expected_periods: int
    available_periods: int
    low_coverage_periods: int
    missing_periods: int
    completeness_percentage: float


def compute_temporal_coverage(
    statuses: list[str], expected_periods: int | None = None
) -> TemporalCoverageSummary:
    total = expected_periods if expected_periods is not None else len(statuses)
    if total <= 0:
        return TemporalCoverageSummary(0, 0, 0, 0, 0.0)
    avail = sum(1 for s in statuses if s == "AVAILABLE")
    low = sum(1 for s in statuses if s == "LOW_COVERAGE")
    missing = max(0, total - avail - low)
    pct = round(((avail + low) / total) * 100.0, 2)
    return TemporalCoverageSummary(
        total_expected_periods=total,
        available_periods=avail,
        low_coverage_periods=low,
        missing_periods=missing,
        completeness_percentage=pct,
    )
