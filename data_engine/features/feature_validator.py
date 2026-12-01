from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from data_engine.features.feature_registry import FeatureDefinitionSpec


@dataclass(frozen=True)
class FeatureQualityCheckResult:
    check_name: str
    status: str  # PASS, WARNING, FAIL, NOT_EVALUATED
    severity: str  # INFO, LOW, MEDIUM, HIGH, CRITICAL
    actual_value: str | None = None
    expected_value: str | None = None
    message: str = ""


@dataclass(frozen=True)
class FeatureValidationReport:
    quality_status: str  # PASS, WARNING, FAIL, NOT_EVALUATED
    checks: list[FeatureQualityCheckResult] = field(default_factory=list)


def validate_feature_value(
    *,
    spec: FeatureDefinitionSpec,
    geo_type: str,
    value: float | None,
    availability_status: str,
    coverage_percentage: float | None,
    unit: str,
    transformation_error: str | None = None,
) -> FeatureValidationReport:
    checks: list[FeatureQualityCheckResult] = []

    # 1. Geographic resolution compatibility (never assign coarse source to district without allocation)
    allowed_geo_map = {
        "district": {"district", "state"},
        "state": {"state", "power_region", "country"},
        "major_port": {"major_port", "port_aggregate"},
        "country": {"country"},
    }
    allowed = allowed_geo_map.get(spec.spatial_resolution, {spec.spatial_resolution})
    if geo_type not in allowed:
        checks.append(
            FeatureQualityCheckResult(
                check_name="feature_geo_resolution_match",
                status="FAIL",
                severity="HIGH",
                actual_value=geo_type,
                expected_value=",".join(sorted(allowed)),
                message=f"Geographic resolution mismatch: {geo_type} incompatible with {spec.spatial_resolution}.",
            )
        )
    else:
        checks.append(
            FeatureQualityCheckResult(
                check_name="feature_geo_resolution_match",
                status="PASS",
                severity="INFO",
                actual_value=geo_type,
                expected_value=",".join(sorted(allowed)),
                message="Geographic resolution matches feature specification.",
            )
        )

    # 2. Unit consistency check
    if unit != spec.unit:
        checks.append(
            FeatureQualityCheckResult(
                check_name="feature_unit_match",
                status="FAIL",
                severity="HIGH",
                actual_value=unit,
                expected_value=spec.unit,
                message=f"Unexpected unit {unit!r}; expected {spec.unit!r}.",
            )
        )

    # 3. Missingness / coverage check
    if transformation_error:
        checks.append(
            FeatureQualityCheckResult(
                check_name="feature_transformation_guard",
                status="WARNING",
                severity="MEDIUM",
                actual_value=transformation_error,
                expected_value="Valid finite transformation",
                message=f"Transformation skipped or flagged: {transformation_error}",
            )
        )

    if value is None or not math.isfinite(value):
        checks.append(
            FeatureQualityCheckResult(
                check_name="feature_value_availability",
                status="WARNING" if availability_status in {"MISSING", "LOW_COVERAGE", "INSUFFICIENT_DATA"} else "FAIL",
                severity="MEDIUM",
                actual_value=str(value),
                expected_value="Finite numeric value",
                message=f"Feature unavailable ({availability_status}).",
            )
        )
    else:
        if coverage_percentage is not None and coverage_percentage < 50.0:
            checks.append(
                FeatureQualityCheckResult(
                    check_name="feature_coverage_threshold",
                    status="WARNING",
                    severity="LOW",
                    actual_value=f"{coverage_percentage:.2f}%",
                    expected_value=">= 50.0%",
                    message="Observation coverage below 50% threshold.",
                )
            )
        else:
            checks.append(
                FeatureQualityCheckResult(
                    check_name="feature_value_availability",
                    status="PASS",
                    severity="INFO",
                    actual_value=str(value),
                    expected_value="Finite numeric value",
                    message="Feature value finite and within coverage policy.",
                )
            )

    statuses = {c.status for c in checks}
    overall = (
        "FAIL"
        if "FAIL" in statuses
        else "WARNING"
        if "WARNING" in statuses
        else "PASS"
    )
    return FeatureValidationReport(quality_status=overall, checks=checks)
