from __future__ import annotations

from dataclasses import dataclass

from data_engine.ingestion.satellite.viirs.config import ViirsQualityPolicy


@dataclass(frozen=True)
class CloudMaskFlags:
    """Decoded bitwise fields from VNP46A2 QF_Cloud_Mask."""

    is_daytime: bool
    land_water_code: int
    cloud_confidence_code: int
    cloud_detected: bool


def decode_qf_cloud_mask(qf_value: int) -> CloudMaskFlags:
    """Decode VNP46A2 QF_Cloud_Mask bitmask according to NASA Black Marble spec.

    - Bit 0: 0 = Night, 1 = Day
    - Bits 1–3: Land/Water background (0=Land & Desert, 1=Land no Desert, 2=Inland Water, 3=Sea Water, 5=Coastal)
    - Bits 4–5: Cloud Mask Quality (0=Poor .. 3=High)
    - Bits 6–7: Cloud Detection Results (0=Confident Clear, 1=Probably Clear, 2=Probably Cloudy, 3=Confident Cloudy)
    """
    is_daytime = bool(qf_value & 0b1)
    land_water_code = (qf_value >> 1) & 0b111
    cloud_confidence_code = (qf_value >> 4) & 0b11
    cloud_state = (qf_value >> 6) & 0b11
    cloud_detected = cloud_state >= 2
    return CloudMaskFlags(
        is_daytime=is_daytime,
        land_water_code=land_water_code,
        cloud_confidence_code=cloud_confidence_code,
        cloud_detected=cloud_detected,
    )


def evaluate_pixel_quality(
    *,
    mandatory_quality_flag: int | None,
    qf_cloud_mask: int | None,
    snow_flag: int | None,
    policy: ViirsQualityPolicy | None = None,
) -> tuple[bool, bool, str]:
    """Evaluate a single VIIRS VNP46A2 pixel's quality flags.

    Returns `(usable_for_gap_filled, is_direct_high_quality, reason)`.
    Direct high-quality (`Mandatory_Quality_Flag == 0` + clear sky) is tracked
    separately from gap-filled / lower-quality observations.
    """
    cfg = policy or ViirsQualityPolicy()

    if mandatory_quality_flag is None:
        return False, False, "missing_mandatory_qa"

    if cfg.exclude_snow_ice and snow_flag is not None and snow_flag == 1:
        return False, False, "snow_ice_contaminated"

    if qf_cloud_mask is not None:
        decoded = decode_qf_cloud_mask(int(qf_cloud_mask))
        if cfg.require_night_only and decoded.is_daytime:
            return False, False, "daytime_pixel"
        if cfg.exclude_clouds and decoded.cloud_detected:
            # Direct retrieval unusable if cloudy; gap-filled may still provide estimate if allowed
            if mandatory_quality_flag == 0:
                return cfg.allow_gap_filled_fallback, False, "cloud_contaminated_direct"
            return cfg.allow_gap_filled_fallback, False, "cloud_contaminated"

    if mandatory_quality_flag == 0:
        return True, True, "high_quality_direct"
    if mandatory_quality_flag == 1:
        return cfg.allow_gap_filled_fallback, False, "lower_quality_retrieval"
    if mandatory_quality_flag == 2:
        return cfg.allow_gap_filled_fallback, False, "gap_filled_estimate"
    return False, False, f"unsupported_qa_flag_{mandatory_quality_flag}"
