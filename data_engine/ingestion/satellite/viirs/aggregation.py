from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

from data_engine.preprocessing.dates import month_bounds


@dataclass(frozen=True)
class DailyViirsSummary:
    """Quality-controlled daily spatial summary for a target geography."""

    observation_date: date
    geo_code: str
    geo_name: str
    geo_type: str
    direct_mean_radiance: float | None
    gap_filled_mean_radiance: float | None
    direct_median_radiance: float | None
    gap_filled_median_radiance: float | None
    direct_p90_radiance: float | None
    valid_pixel_count: int
    high_quality_pixel_count: int
    total_pixel_count: int

    @property
    def pixel_coverage_pct(self) -> float:
        if self.total_pixel_count <= 0:
            return 0.0
        return round((self.valid_pixel_count / self.total_pixel_count) * 100.0, 2)

    @property
    def high_quality_coverage_pct(self) -> float:
        if self.total_pixel_count <= 0:
            return 0.0
        return round((self.high_quality_pixel_count / self.total_pixel_count) * 100.0, 2)


def aggregate_daily_to_monthly(
    daily_summaries: list[DailyViirsSummary],
) -> list[dict[str, Any]]:
    """Aggregate daily quality-controlled VIIRS summaries into monthly records."""
    grouped: dict[tuple[str, int, int], list[DailyViirsSummary]] = defaultdict(list)
    for item in daily_summaries:
        grouped[(item.geo_code, item.observation_date.year, item.observation_date.month)].append(
            item
        )

    monthly_records: list[dict[str, Any]] = []
    for (geo_code, year, month), items in sorted(grouped.items()):
        p_start, p_end = month_bounds(year, month)
        direct_means = [d.direct_mean_radiance for d in items if d.direct_mean_radiance is not None]
        gap_means = [
            d.gap_filled_mean_radiance for d in items if d.gap_filled_mean_radiance is not None
        ]
        direct_medians = [
            d.direct_median_radiance for d in items if d.direct_median_radiance is not None
        ]
        p90_vals = [d.direct_p90_radiance for d in items if d.direct_p90_radiance is not None]

        avg_coverage = (
            round(sum(d.pixel_coverage_pct for d in items) / len(items), 2)
            if items
            else 0.0
        )
        avg_hq_coverage = (
            round(sum(d.high_quality_coverage_pct for d in items) / len(items), 2)
            if items
            else 0.0
        )
        total_valid_pixels = sum(d.valid_pixel_count for d in items)

        sample = items[0]
        monthly_records.append(
            {
                "geo_code": geo_code,
                "geo_name": sample.geo_name,
                "geo_type": sample.geo_type,
                "period_start": p_start,
                "period_end": p_end,
                "direct_mean_radiance": round(statistics.mean(direct_means), 4)
                if direct_means
                else None,
                "gap_filled_mean_radiance": round(statistics.mean(gap_means), 4)
                if gap_means
                else None,
                "direct_median_radiance": round(statistics.median(direct_medians), 4)
                if direct_medians
                else None,
                "direct_p90_radiance": round(statistics.mean(p90_vals), 4)
                if p90_vals
                else None,
                "valid_observation_count": len(direct_means),
                "total_days_observed": len(items),
                "valid_pixel_count": total_valid_pixels,
                "pixel_coverage_pct": avg_coverage,
                "high_quality_coverage_pct": avg_hq_coverage,
            }
        )

    return monthly_records
