from __future__ import annotations

import math

from data_engine.core.contracts import NormalizedObservation, QualityCheckRecord


_NON_NEGATIVE_METRICS = {
    "ntl_mean_radiance",
    "ntl_median_radiance",
    "ntl_p90_radiance",
    "ntl_valid_pixel_count",
    "electricity_generation_daily",
    "electricity_generation_monthly",
    "electricity_generation_fy_cumulative",
    "electricity_installed_capacity",
    "electricity_monitored_capacity",
    "port_cargo_handled",
    "port_cargo_fy_cumulative",
    "commodity_cargo_handled",
    "iip_index",
}

_SIGNED_OR_PERCENT_METRICS = {
    "electricity_generation_deviation",
    "electricity_generation_deviation_pct",
    "port_cargo_yoy_pct",
    "gdp_growth_pct",
}


def run_structural_checks(obs: NormalizedObservation) -> list[QualityCheckRecord]:
    checks: list[QualityCheckRecord] = []

    period_valid = obs.period_start <= obs.period_end
    checks.append(
        QualityCheckRecord(
            check_name="structural_period_order",
            status="PASSED" if period_valid else "FAILED",
            severity="info" if period_valid else "error",
            expected_condition="period_start <= period_end",
            actual_result=f"{obs.period_start} .. {obs.period_end}",
            record_reference=f"{obs.geo_code}:{obs.metric}:{obs.period_start}",
        )
    )

    geo_valid = bool(obs.geo_code and obs.geo_code != "UNRESOLVED")
    checks.append(
        QualityCheckRecord(
            check_name="structural_geo_resolution",
            status="PASSED" if geo_valid else "QUARANTINED",
            severity="info" if geo_valid else "warning",
            expected_condition="Resolved canonical geo_code",
            actual_result=obs.geo_code,
            record_reference=obs.geo_name,
        )
    )

    unit_valid = bool(obs.unit and obs.unit != "unknown")
    checks.append(
        QualityCheckRecord(
            check_name="structural_unit_present",
            status="PASSED" if unit_valid else "FAILED",
            severity="info" if unit_valid else "error",
            expected_condition="Known normalized unit",
            actual_result=obs.unit,
            record_reference=f"{obs.metric}",
        )
    )
    return checks


def run_statistical_checks(obs: NormalizedObservation) -> list[QualityCheckRecord]:
    checks: list[QualityCheckRecord] = []
    if obs.value is None or not math.isfinite(obs.value):
        checks.append(
            QualityCheckRecord(
                check_name="statistical_numeric_finite",
                status="FAILED",
                severity="error",
                expected_condition="Finite float value",
                actual_result=str(obs.value),
                record_reference=f"{obs.geo_code}:{obs.metric}:{obs.period_start}",
            )
        )
        return checks

    if obs.metric in _NON_NEGATIVE_METRICS and obs.value < 0:
        checks.append(
            QualityCheckRecord(
                check_name="statistical_non_negative",
                status="FAILED",
                severity="error",
                expected_condition="value >= 0 for physical quantity",
                actual_result=str(obs.value),
                record_reference=f"{obs.geo_code}:{obs.metric}:{obs.period_start}",
            )
        )
    else:
        checks.append(
            QualityCheckRecord(
                check_name="statistical_numeric_finite",
                status="PASSED",
                severity="info",
                expected_condition="Finite and domain-valid numeric value",
                actual_result=str(obs.value),
                record_reference=f"{obs.geo_code}:{obs.metric}:{obs.period_start}",
            )
        )
    return checks


def run_source_specific_checks(obs: NormalizedObservation) -> list[QualityCheckRecord]:
    checks: list[QualityCheckRecord] = []
    meta = obs.metadata or {}

    if obs.source_code == "nasa_viirs":
        coverage_pct = meta.get("pixel_coverage_pct")
        if coverage_pct is not None:
            if coverage_pct < 10.0:
                checks.append(
                    QualityCheckRecord(
                        check_name="viirs_pixel_coverage",
                        status="QUARANTINED",
                        severity="warning",
                        expected_condition="pixel_coverage_pct >= 10%",
                        actual_result=f"{coverage_pct:.2f}%",
                        record_reference=f"{obs.geo_code}:{obs.period_start}",
                    )
                )
            elif coverage_pct < 50.0:
                checks.append(
                    QualityCheckRecord(
                        check_name="viirs_pixel_coverage",
                        status="WARNING",
                        severity="warning",
                        expected_condition="pixel_coverage_pct >= 50% preferred",
                        actual_result=f"{coverage_pct:.2f}%",
                        record_reference=f"{obs.geo_code}:{obs.period_start}",
                    )
                )
            else:
                checks.append(
                    QualityCheckRecord(
                        check_name="viirs_pixel_coverage",
                        status="PASSED",
                        severity="info",
                        expected_condition="pixel_coverage_pct >= 50%",
                        actual_result=f"{coverage_pct:.2f}%",
                        record_reference=f"{obs.geo_code}:{obs.period_start}",
                    )
                )

    elif obs.source_code == "mospi":
        has_base = bool(meta.get("base_year"))
        checks.append(
            QualityCheckRecord(
                check_name="mospi_base_year_present",
                status="PASSED" if has_base else "WARNING",
                severity="info" if has_base else "warning",
                expected_condition="base_year recorded in metadata",
                actual_result=str(meta.get("base_year")),
                record_reference=f"{obs.dataset_code}:{obs.metric}",
            )
        )

    elif obs.source_code == "ports":
        if obs.revision_status in {"provisional", "advance"}:
            checks.append(
                QualityCheckRecord(
                    check_name="ports_revision_status",
                    status="WARNING",
                    severity="warning",
                    expected_condition="Track provisional/advance release status",
                    actual_result=obs.revision_status,
                    record_reference=f"{obs.geo_code}:{obs.period_start}",
                )
            )
    return checks
