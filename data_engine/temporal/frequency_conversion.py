from __future__ import annotations

import calendar
import statistics
from collections import defaultdict
from datetime import date
from typing import Any

from data_engine.temporal.temporal_alignment import (
    ALIGNMENT_VERSION,
    AlignedObservationRecord,
    align_period_key,
    passes_as_of_filter,
)


def aggregate_daily_observations_to_monthly(
    observations: list[dict[str, Any]],
    *,
    agg_method: str = "sum",
    min_coverage_pct: float = 10.0,
    as_of_date: date | None = None,
) -> list[AlignedObservationRecord]:
    """Aggregate daily observations to monthly features with explicit coverage accounting.

    Never extrapolates partial months up to a full month; records exact
    `coverage_percentage = (observed_days / days_in_month) * 100`.
    """
    grouped: dict[tuple[str, str, str, int, int], list[dict[str, Any]]] = defaultdict(list)
    for obs in observations:
        if obs.get("period_frequency") != "daily":
            continue
        p_start = obs["period_start"]
        if isinstance(p_start, str):
            p_start = date.fromisoformat(p_start)
        p_end = obs.get("period_end", p_start)
        if isinstance(p_end, str):
            p_end = date.fromisoformat(p_end)
        pub_at = obs.get("published_at")
        if not passes_as_of_filter(period_end=p_end, published_at=pub_at, as_of_date=as_of_date):
            continue
        key = (
            str(obs["source_code"]),
            str(obs["geo_code"]),
            str(obs["metric"]),
            p_start.year,
            p_start.month,
        )
        grouped[key].append({**obs, "_p_start": p_start, "_p_end": p_end})

    results: list[AlignedObservationRecord] = []
    for (src, geo_code, metric, year, month), items in sorted(grouped.items()):
        days_in_month = calendar.monthrange(year, month)[1]
        unique_days = {it["_p_start"] for it in items if it.get("value") is not None}
        vals = [float(it["value"]) for it in items if it.get("value") is not None]

        coverage_pct = round((len(unique_days) / days_in_month) * 100.0, 2)
        aligned_label, m_start, m_end = align_period_key(date(year, month, 1), "monthly")

        if not vals or coverage_pct < min_coverage_pct:
            availability = "LOW_COVERAGE" if vals else "MISSING"
            agg_val = None if not vals else (sum(vals) if agg_method == "sum" else statistics.mean(vals))
        else:
            availability = "AVAILABLE" if coverage_pct >= 50.0 else "LOW_COVERAGE"
            agg_val = sum(vals) if agg_method == "sum" else statistics.mean(vals)

        sample = items[0]
        results.append(
            AlignedObservationRecord(
                source_observation_id=str(sample.get("id")) if sample.get("id") else None,
                source_snapshot_id=str(sample.get("raw_asset_id")) if sample.get("raw_asset_id") else None,
                source_code=src,
                dataset_code=str(sample.get("dataset_code", "default")),
                geo_code=geo_code,
                geo_name=str(sample.get("geo_name", geo_code)),
                geo_type=str(sample.get("geo_type", "unknown")),
                metric=metric,
                source_period_start=min(it["_p_start"] for it in items),
                source_period_end=max(it["_p_end"] for it in items),
                source_frequency="daily",
                aligned_period=aligned_label,
                aligned_period_start=m_start,
                aligned_period_end=m_end,
                alignment_method=f"daily_{agg_method}_to_monthly",
                alignment_version=ALIGNMENT_VERSION,
                availability_status=availability,
                value=round(agg_val, 4) if agg_val is not None else None,
                unit=str(sample.get("unit", "unknown")),
                coverage_percentage=coverage_pct,
                input_quality_status=str(sample.get("quality_status", "ACCEPTED")),
                metadata={
                    "observed_days": len(unique_days),
                    "expected_days_in_month": days_in_month,
                    "source_observation_ids": [str(it.get("id")) for it in items if it.get("id")],
                },
            )
        )
    return results
