from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from shapely.geometry import MultiPolygon


@dataclass(frozen=True)
class SpatialPixelStats:
    """Zonal statistics for a single polygon using pixel-centre allocation."""

    geo_code: str
    geo_name: str
    mean_radiance: float | None
    median_radiance: float | None
    min_radiance: float | None
    max_radiance: float | None
    std_radiance: float | None
    p25_radiance: float | None
    p75_radiance: float | None
    p90_radiance: float | None
    total_pixels: int
    valid_pixels: int
    invalid_pixels: int
    high_quality_pixels: int
    gap_filled_pixels: int
    valid_pixel_percentage: float
    quality_coverage_percentage: float
    allocation_method: str = "pixel_centre"


def aggregate_polygon_zonal_stats(
    *,
    geo_code: str,
    geo_name: str,
    polygon: MultiPolygon,
    radiance_values: np.ndarray,
    direct_hq_mask: np.ndarray,
    gap_filled_mask: np.ndarray,
    raster_transform: Any,
    use_gap_filled: bool = False,
) -> SpatialPixelStats:
    """Compute zonal radiance statistics inside `polygon` via pixel-centre containment.

    Using `all_touched=False` (pixel-centre allocation) ensures adjacent district
    polygons never double-count the same 500m VIIRS pixel.
    """
    from rasterio.features import geometry_mask

    height, width = radiance_values.shape
    outside_mask = geometry_mask(
        [polygon],
        out_shape=(height, width),
        transform=raster_transform,
        all_touched=False,
    )
    inside = ~outside_mask
    total_pixels = int(np.count_nonzero(inside))

    if total_pixels == 0:
        return SpatialPixelStats(
            geo_code=geo_code,
            geo_name=geo_name,
            mean_radiance=None,
            median_radiance=None,
            min_radiance=None,
            max_radiance=None,
            std_radiance=None,
            p25_radiance=None,
            p75_radiance=None,
            p90_radiance=None,
            total_pixels=0,
            valid_pixels=0,
            invalid_pixels=0,
            high_quality_pixels=0,
            gap_filled_pixels=0,
            valid_pixel_percentage=0.0,
            quality_coverage_percentage=0.0,
        )

    hq_inside = inside & direct_hq_mask
    gf_inside = inside & gap_filled_mask
    usable_inside = hq_inside | gf_inside if use_gap_filled else hq_inside

    hq_count = int(np.count_nonzero(hq_inside))
    gf_count = int(np.count_nonzero(gf_inside))
    valid_count = int(np.count_nonzero(usable_inside))
    invalid_count = total_pixels - valid_count

    valid_pct = round((valid_count / total_pixels) * 100.0, 2)
    hq_pct = round((hq_count / total_pixels) * 100.0, 2)

    if valid_count == 0:
        return SpatialPixelStats(
            geo_code=geo_code,
            geo_name=geo_name,
            mean_radiance=None,
            median_radiance=None,
            min_radiance=None,
            max_radiance=None,
            std_radiance=None,
            p25_radiance=None,
            p75_radiance=None,
            p90_radiance=None,
            total_pixels=total_pixels,
            valid_pixels=0,
            invalid_pixels=invalid_count,
            high_quality_pixels=hq_count,
            gap_filled_pixels=gf_count,
            valid_pixel_percentage=valid_pct,
            quality_coverage_percentage=hq_pct,
        )

    vals = radiance_values[usable_inside]
    return SpatialPixelStats(
        geo_code=geo_code,
        geo_name=geo_name,
        mean_radiance=round(float(np.mean(vals)), 4),
        median_radiance=round(float(np.median(vals)), 4),
        min_radiance=round(float(np.min(vals)), 4),
        max_radiance=round(float(np.max(vals)), 4),
        std_radiance=round(float(np.std(vals)), 4),
        p25_radiance=round(float(np.percentile(vals, 25)), 4),
        p75_radiance=round(float(np.percentile(vals, 75)), 4),
        p90_radiance=round(float(np.percentile(vals, 90)), 4),
        total_pixels=total_pixels,
        valid_pixels=valid_count,
        invalid_pixels=invalid_count,
        high_quality_pixels=hq_count,
        gap_filled_pixels=gf_count,
        valid_pixel_percentage=valid_pct,
        quality_coverage_percentage=hq_pct,
    )
