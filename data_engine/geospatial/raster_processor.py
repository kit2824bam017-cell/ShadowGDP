from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from data_engine.ingestion.satellite.viirs.config import ViirsQualityPolicy


@dataclass
class ViirsQualityMasks:
    """Boolean quality masks computed for a VNP46A2 raster tile."""

    direct_high_quality_mask: np.ndarray
    gap_filled_usable_mask: np.ndarray
    invalid_mask: np.ndarray
    total_pixels: int
    high_quality_pixels: int
    gap_filled_pixels: int
    invalid_pixels: int


def compute_viirs_raster_masks(
    *,
    direct_radiance: np.ndarray,
    gap_filled_radiance: np.ndarray | None,
    mandatory_qa: np.ndarray,
    qf_cloud_mask: np.ndarray | None = None,
    snow_flag: np.ndarray | None = None,
    nodata_value: float | None = None,
    policy: ViirsQualityPolicy | None = None,
) -> ViirsQualityMasks:
    """Apply NASA VNP46A2 quality bitmasks without conflating gap-filled with direct pixels."""
    cfg = policy or ViirsQualityPolicy()

    finite_direct = np.isfinite(direct_radiance) & (direct_radiance >= 0.0)
    if nodata_value is not None:
        finite_direct &= direct_radiance != nodata_value

    qa_int = np.where(np.isfinite(mandatory_qa), mandatory_qa, 255).astype(np.int32)
    night_ok = np.ones_like(qa_int, dtype=bool)
    clear_ok = np.ones_like(qa_int, dtype=bool)
    snow_ok = np.ones_like(qa_int, dtype=bool)

    if qf_cloud_mask is not None:
        qf_int = np.where(np.isfinite(qf_cloud_mask), qf_cloud_mask, 0).astype(np.int32)
        if cfg.require_night_only:
            night_ok = (qf_int & 0b1) == 0
        if cfg.exclude_clouds:
            cloud_state = (qf_int >> 6) & 0b11
            clear_ok = cloud_state < 2

    if snow_flag is not None and cfg.exclude_snow_ice:
        snow_int = np.where(np.isfinite(snow_flag), snow_flag, 0).astype(np.int32)
        snow_ok = snow_int == 0

    direct_hq_mask = finite_direct & (qa_int == 0) & night_ok & clear_ok & snow_ok

    if gap_filled_radiance is not None and cfg.allow_gap_filled_fallback:
        finite_gf = np.isfinite(gap_filled_radiance) & (gap_filled_radiance >= 0.0)
        if nodata_value is not None:
            finite_gf &= gap_filled_radiance != nodata_value
        gap_filled_mask = (
            finite_gf & (~direct_hq_mask) & np.isin(qa_int, [1, 2]) & night_ok & snow_ok
        )
    else:
        gap_filled_mask = np.zeros_like(direct_hq_mask, dtype=bool)

    invalid_mask = ~(direct_hq_mask | gap_filled_mask)

    return ViirsQualityMasks(
        direct_high_quality_mask=direct_hq_mask,
        gap_filled_usable_mask=gap_filled_mask,
        invalid_mask=invalid_mask,
        total_pixels=int(direct_radiance.size),
        high_quality_pixels=int(np.count_nonzero(direct_hq_mask)),
        gap_filled_pixels=int(np.count_nonzero(gap_filled_mask)),
        invalid_pixels=int(np.count_nonzero(invalid_mask)),
    )


def load_vnp46a2_geotiff(path: Path) -> dict[str, Any]:
    """Read a clipped GeoTIFF exported from Earth Engine / LAADS DAAC via Rasterio."""
    import rasterio

    with rasterio.open(path) as src:
        descriptions = [d or f"band_{i+1}" for i, d in enumerate(src.descriptions)]
        band_map: dict[str, np.ndarray] = {}
        for idx, name in enumerate(descriptions, start=1):
            band_map[name] = src.read(idx).astype(np.float64)

        return {
            "crs": str(src.crs),
            "transform": src.transform,
            "width": src.width,
            "height": src.height,
            "nodata": src.nodata,
            "bands": band_map,
        }
