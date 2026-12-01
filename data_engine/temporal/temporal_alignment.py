from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


ALIGNMENT_VERSION = "1.0.0"


@dataclass(frozen=True)
class AlignedObservationRecord:
    """Temporally aligned observation preserving original source frequency and vintage."""

    source_observation_id: str | None
    source_snapshot_id: str | None
    source_code: str
    dataset_code: str
    geo_code: str
    geo_name: str
    geo_type: str
    metric: str
    source_period_start: date
    source_period_end: date
    source_frequency: str
    aligned_period: str
    aligned_period_start: date
    aligned_period_end: date
    alignment_method: str
    alignment_version: str
    availability_status: str  # AVAILABLE, LOW_COVERAGE, MISSING, AS_OF_EXCLUDED
    value: float | None
    unit: str
    coverage_percentage: float
    input_quality_status: str
    published_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def align_period_key(period_start: date, target_frequency: str) -> tuple[str, date, date]:
    """Compute aligned period label and bounds without interpolating coarse series."""
    if target_frequency == "daily":
        return period_start.isoformat(), period_start, period_start
    if target_frequency == "monthly":
        last_day = calendar.monthrange(period_start.year, period_start.month)[1]
        return (
            f"{period_start.year:04d}-{period_start.month:02d}",
            date(period_start.year, period_start.month, 1),
            date(period_start.year, period_start.month, last_day),
        )
    if target_frequency == "quarterly":
        # Indian FY quarter label
        m = period_start.month
        if 4 <= m <= 6:
            fy_start, q = period_start.year, "Q1"
            q_start, q_end = date(fy_start, 4, 1), date(fy_start, 6, 30)
        elif 7 <= m <= 9:
            fy_start, q = period_start.year, "Q2"
            q_start, q_end = date(fy_start, 7, 1), date(fy_start, 9, 30)
        elif 10 <= m <= 12:
            fy_start, q = period_start.year, "Q3"
            q_start, q_end = date(fy_start, 10, 1), date(fy_start, 12, 31)
        else:
            fy_start, q = period_start.year - 1, "Q4"
            q_start = date(period_start.year, 1, 1)
            q_end = date(period_start.year, 3, 31)
        return f"FY{fy_start}-{(fy_start+1)%100:02d}-{q}", q_start, q_end
    return f"{period_start.year:04d}", date(period_start.year, 1, 1), date(period_start.year, 12, 31)


def passes_as_of_filter(
    *,
    period_end: date,
    published_at: datetime | None,
    as_of_date: date | None,
) -> bool:
    """Prevent look-ahead bias by enforcing historical as-of availability."""
    if as_of_date is None:
        return True
    if period_end > as_of_date:
        return False
    if published_at is not None and published_at.date() > as_of_date:
        return False
    return True
