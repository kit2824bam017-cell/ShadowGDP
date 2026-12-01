from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ViirsQualityPolicy:
    """Configurable pixel quality filtering policy for NASA VNP46A2."""

    require_night_only: bool = True
    exclude_snow_ice: bool = True
    exclude_clouds: bool = True
    allow_gap_filled_fallback: bool = True
    min_pixel_coverage_pct: float = 10.0
    preferred_pixel_coverage_pct: float = 50.0


@dataclass(frozen=True)
class ViirsConfig:
    """Configuration for NASA VIIRS VNP46A2 acquisition via Google Earth Engine."""

    collection_id: str = "NASA/VIIRS/002/VNP46A2"
    scale_meters: int = 500
    target_region_code: str = "IND-TN"
    target_region_name: str = "Tamil Nadu"
    # Bounding box fallback for Tamil Nadu [west, south, east, north]
    tamil_nadu_bbox: tuple[float, float, float, float] = (76.20, 8.05, 80.35, 13.57)
    bands: tuple[str, ...] = (
        "DNB_BRDF_Corrected_NTL",
        "Gap_Filled_DNB_BRDF_Corrected_NTL",
        "DNB_Lunar_Irradiance",
        "Latest_High_Quality_Retrieval",
        "Mandatory_Quality_Flag",
        "QF_Cloud_Mask",
        "Snow_Flag",
    )
    quality_policy: ViirsQualityPolicy = field(default_factory=ViirsQualityPolicy)
