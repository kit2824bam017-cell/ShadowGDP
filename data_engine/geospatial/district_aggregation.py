from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from shapely.geometry import MultiPolygon

from data_engine.geospatial.raster_processor import compute_viirs_raster_masks
from data_engine.geospatial.spatial_aggregation import (
    SpatialPixelStats,
    aggregate_polygon_zonal_stats,
)
from data_engine.ingestion.satellite.viirs.config import ViirsQualityPolicy
from data_engine.preprocessing.dates import month_bounds


@dataclass(frozen=True)
class DistrictCoverageThresholds:
    """Configurable coverage thresholds for district-month VIIRS classification."""

    valid_pixel_pct_threshold: float = 50.0
    low_coverage_pixel_pct_threshold: float = 10.0
    min_valid_days_for_valid: int = 1


@dataclass(frozen=True)
class DistrictMonthlyViirsAggregate:
    geo_code: str
    geo_name: str
    period_start: date
    period_end: date
    availability_status: str  # VALID, LOW_COVERAGE, INSUFFICIENT_DATA, PROCESSING_ERROR
    mean_radiance: float | None
    median_radiance: float | None
    min_radiance: float | None
    max_radiance: float | None
    std_radiance: float | None
    p25_radiance: float | None
    p75_radiance: float | None
    p90_radiance: float | None
    valid_observation_days: int
    total_observation_days: int
    valid_pixel_count: int
    total_pixel_count: int
    valid_pixel_percentage: float
    quality_coverage_percentage: float
    band_source: str
    allocation_method: str


def classify_district_coverage(
    *,
    valid_pixel_pct: float,
    valid_days: int,
    thresholds: DistrictCoverageThresholds | None = None,
) -> str:
    cfg = thresholds or DistrictCoverageThresholds()
    if valid_days <= 0 or valid_pixel_pct < cfg.low_coverage_pixel_pct_threshold:
        return "INSUFFICIENT_DATA"
    if (
        valid_pixel_pct < cfg.valid_pixel_pct_threshold
        or valid_days < cfg.min_valid_days_for_valid
    ):
        return "LOW_COVERAGE"
    return "VALID"


def aggregate_raster_to_districts(
    *,
    districts: list[tuple[str, str, MultiPolygon]],
    direct_radiance: np.ndarray,
    gap_filled_radiance: np.ndarray | None,
    mandatory_qa: np.ndarray,
    qf_cloud_mask: np.ndarray | None,
    snow_flag: np.ndarray | None,
    raster_transform: Any,
    nodata_value: float | None = None,
    policy: ViirsQualityPolicy | None = None,
    use_gap_filled: bool = False,
) -> list[SpatialPixelStats]:
    """Run VNP46A2 quality filtering and pixel-centre zonal stats across all districts."""
    masks = compute_viirs_raster_masks(
        direct_radiance=direct_radiance,
        gap_filled_radiance=gap_filled_radiance,
        mandatory_qa=mandatory_qa,
        qf_cloud_mask=qf_cloud_mask,
        snow_flag=snow_flag,
        nodata_value=nodata_value,
        policy=policy,
    )
    active_radiance = (
        np.where(masks.direct_high_quality_mask, direct_radiance, gap_filled_radiance)
        if use_gap_filled and gap_filled_radiance is not None
        else direct_radiance
    )

    results: list[SpatialPixelStats] = []
    for geo_code, geo_name, poly in districts:
        stats = aggregate_polygon_zonal_stats(
            geo_code=geo_code,
            geo_name=geo_name,
            polygon=poly,
            radiance_values=active_radiance,
            direct_hq_mask=masks.direct_high_quality_mask,
            gap_filled_mask=masks.gap_filled_usable_mask,
            raster_transform=raster_transform,
            use_gap_filled=use_gap_filled,
        )
        results.append(stats)
    return results


def aggregate_district_daily_to_monthly(
    daily_records: list[tuple[date, SpatialPixelStats]],
    *,
    band_source: str = "DNB_BRDF_Corrected_NTL",
    thresholds: DistrictCoverageThresholds | None = None,
) -> list[DistrictMonthlyViirsAggregate]:
    """Aggregate daily district pixel statistics into monthly district features."""
    grouped: dict[tuple[str, int, int], list[tuple[date, SpatialPixelStats]]] = defaultdict(list)
    for obs_date, stats in daily_records:
        grouped[(stats.geo_code, obs_date.year, obs_date.month)].append((obs_date, stats))

    aggregates: list[DistrictMonthlyViirsAggregate] = []
    for (geo_code, year, month), items in sorted(grouped.items()):
        p_start, p_end = month_bounds(year, month)
        sample_name = items[0][1].geo_name
        alloc_method = items[0][1].allocation_method

        valid_items = [s for _, s in items if s.mean_radiance is not None and s.valid_pixels > 0]
        avg_valid_pct = round(sum(s.valid_pixel_percentage for _, s in items) / len(items), 2)
        avg_hq_pct = round(sum(s.quality_coverage_percentage for _, s in items) / len(items), 2)
        status = classify_district_coverage(
            valid_pixel_pct=avg_valid_pct,
            valid_days=len(valid_items),
            thresholds=thresholds,
        )

        total_px = sum(s.total_pixels for _, s in items)
        valid_px = sum(s.valid_pixels for _, s in items)

        if status == "INSUFFICIENT_DATA" or not valid_items:
            aggregates.append(
                DistrictMonthlyViirsAggregate(
                    geo_code=geo_code,
                    geo_name=sample_name,
                    period_start=p_start,
                    period_end=p_end,
                    availability_status="INSUFFICIENT_DATA",
                    mean_radiance=None,
                    median_radiance=None,
                    min_radiance=None,
                    max_radiance=None,
                    std_radiance=None,
                    p25_radiance=None,
                    p75_radiance=None,
                    p90_radiance=None,
                    valid_observation_days=len(valid_items),
                    total_observation_days=len(items),
                    valid_pixel_count=valid_px,
                    total_pixel_count=total_px,
                    valid_pixel_percentage=avg_valid_pct,
                    quality_coverage_percentage=avg_hq_pct,
                    band_source=band_source,
                    allocation_method=alloc_method,
                )
            )
            continue

        aggregates.append(
            DistrictMonthlyViirsAggregate(
                geo_code=geo_code,
                geo_name=sample_name,
                period_start=p_start,
                period_end=p_end,
                availability_status=status,
                mean_radiance=round(statistics.mean(s.mean_radiance for s in valid_items if s.mean_radiance is not None), 4),
                median_radiance=round(statistics.median(s.median_radiance for s in valid_items if s.median_radiance is not None), 4),
                min_radiance=round(min(s.min_radiance for s in valid_items if s.min_radiance is not None), 4),
                max_radiance=round(max(s.max_radiance for s in valid_items if s.max_radiance is not None), 4),
                std_radiance=round(statistics.mean(s.std_radiance for s in valid_items if s.std_radiance is not None), 4),
                p25_radiance=round(statistics.mean(s.p25_radiance for s in valid_items if s.p25_radiance is not None), 4),
                p75_radiance=round(statistics.mean(s.p75_radiance for s in valid_items if s.p75_radiance is not None), 4),
                p90_radiance=round(statistics.mean(s.p90_radiance for s in valid_items if s.p90_radiance is not None), 4),
                valid_observation_days=len(valid_items),
                total_observation_days=len(items),
                valid_pixel_count=valid_px,
                total_pixel_count=total_px,
                valid_pixel_percentage=avg_valid_pct,
                quality_coverage_percentage=avg_hq_pct,
                band_source=band_source,
                allocation_method=alloc_method,
            )
        )

    return aggregates
