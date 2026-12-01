from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings, get_data_engine_settings
from data_engine.core.exceptions import AuthenticationError
from data_engine.features.feature_builder import safe_log1p, safe_percentage_change
from data_engine.features.feature_lineage import (
    FeaturePersistenceManager,
    GeneratedFeatureRecord,
)
from data_engine.features.feature_registry import FEATURE_REGISTRY
from data_engine.features.feature_validator import validate_feature_value
from data_engine.features.feature_versioning import (
    CURRENT_FEATURE_VERSION,
    TRANSFORMATION_VERSION,
)
from data_engine.geospatial.district_aggregation import (
    DistrictCoverageThresholds,
    DistrictMonthlyViirsAggregate,
    aggregate_district_daily_to_monthly,
    aggregate_raster_to_districts,
)
from data_engine.geospatial.raster_processor import load_vnp46a2_geotiff
from data_engine.ingestion.satellite.viirs.earth_engine import check_earth_engine_credentials
from data_engine.temporal.temporal_alignment import ALIGNMENT_VERSION, align_period_key


def build_viirs_features_from_monthly_aggregates(
    aggregates: list[DistrictMonthlyViirsAggregate],
    *,
    geo_type: str = "district",
    source_snapshot_ids: list[str] | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Convert district-month VIIRS aggregates into versioned, validated feature observations."""
    records: list[GeneratedFeatureRecord] = []
    prev_mean_by_geo: dict[str, float | None] = {}

    for agg in sorted(aggregates, key=lambda a: (a.geo_code, a.period_start)):
        aligned_label, _, _ = align_period_key(agg.period_start, "monthly")
        availability = (
            "AVAILABLE"
            if agg.availability_status == "VALID"
            else agg.availability_status
        )
        base_meta = {
            "band_source": agg.band_source,
            "allocation_method": agg.allocation_method,
            "valid_observation_days": agg.valid_observation_days,
            "total_observation_days": agg.total_observation_days,
            "valid_pixel_count": agg.valid_pixel_count,
            "total_pixel_count": agg.total_pixel_count,
            "quality_coverage_percentage": agg.quality_coverage_percentage,
        }

        def _make_record(
            code: str,
            val: float | None,
            unit: str,
            transform: str,
            err: str | None = None,
        ) -> GeneratedFeatureRecord:
            spec = FEATURE_REGISTRY[code]
            validation = validate_feature_value(
                spec=spec,
                geo_type=geo_type,
                value=val,
                availability_status=availability,
                coverage_percentage=agg.valid_pixel_percentage,
                unit=unit,
                transformation_error=err,
            )
            return GeneratedFeatureRecord(
                feature_code=code,
                geo_code=agg.geo_code,
                geo_name=agg.geo_name,
                geo_type=geo_type,
                period_start=agg.period_start,
                period_end=agg.period_end,
                original_frequency="monthly",
                aligned_period=aligned_label,
                alignment_method="daily_zonal_to_monthly",
                alignment_version=ALIGNMENT_VERSION,
                availability_status=availability,
                value=val,
                unit=unit,
                coverage_percentage=agg.valid_pixel_percentage,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_snapshot_ids=source_snapshot_ids or [],
                transformation=transform,
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status=agg.availability_status,
                metadata=base_meta,
            )

        records.append(_make_record("VIIRS_RADIANCE_MEAN", agg.mean_radiance, "nW/cm2/sr", "identity"))
        records.append(_make_record("VIIRS_RADIANCE_MEDIAN", agg.median_radiance, "nW/cm2/sr", "identity"))
        records.append(_make_record("VIIRS_RADIANCE_P90", agg.p90_radiance, "nW/cm2/sr", "identity"))
        records.append(
            _make_record(
                "VIIRS_VALID_PIXEL_PERCENTAGE",
                agg.valid_pixel_percentage,
                "Percent",
                "identity",
            )
        )

        log_val, log_err = safe_log1p(agg.mean_radiance)
        records.append(_make_record("VIIRS_RADIANCE_LOG", log_val, "log_nW/cm2/sr", "log1p", log_err))

        prev_val = prev_mean_by_geo.get(agg.geo_code)
        mom_val, mom_err = safe_percentage_change(agg.mean_radiance, prev_val)
        records.append(
            _make_record(
                "VIIRS_RADIANCE_MOM_CHANGE",
                mom_val,
                "Percent",
                "pct_change_mom",
                mom_err if prev_val is not None else None,
            )
        )
        prev_mean_by_geo[agg.geo_code] = agg.mean_radiance

    manager = FeaturePersistenceManager(settings=settings, db=db)
    summary = manager.persist_batch(
        run_type="viirs_district_features",
        source_dataset="vnp46a2_ntl",
        records=records,
        dry_run=dry_run,
    )
    summary["aggregates_processed"] = len(aggregates)
    return summary


def process_local_viirs_geotiffs(
    *,
    geotiff_paths: list[tuple[date, Path]],
    districts: list[tuple[str, str, Any]],
    thresholds: DistrictCoverageThresholds | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Process locally exported VNP46A2 GeoTIFFs over district polygons."""
    daily_stats = []
    for obs_date, path in geotiff_paths:
        raster = load_vnp46a2_geotiff(path)
        bands = raster["bands"]
        direct = bands.get("DNB_BRDF_Corrected_NTL") or next(iter(bands.values()))
        gap_filled = bands.get("Gap_Filled_DNB_BRDF_Corrected_NTL")
        qa = bands.get("Mandatory_Quality_Flag")
        if qa is None:
            raise ValueError(f"Raster {path} is missing Mandatory_Quality_Flag band.")
        qf_cloud = bands.get("QF_Cloud_Mask")
        snow = bands.get("Snow_Flag")

        stats_list = aggregate_raster_to_districts(
            districts=districts,
            direct_radiance=direct,
            gap_filled_radiance=gap_filled,
            mandatory_qa=qa,
            qf_cloud_mask=qf_cloud,
            snow_flag=snow,
            raster_transform=raster["transform"],
            nodata_value=raster["nodata"],
        )
        for st in stats_list:
            daily_stats.append((obs_date, st))

    monthly_aggs = aggregate_district_daily_to_monthly(daily_stats, thresholds=thresholds)
    return build_viirs_features_from_monthly_aggregates(
        monthly_aggs,
        settings=settings,
        db=db,
        dry_run=dry_run,
    )


def run_viirs_feature_pipeline(
    *,
    start_date: date,
    end_date: date,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Entrypoint for CLI/API VIIRS district processing."""
    cfg = settings or get_data_engine_settings()
    ok, message = check_earth_engine_credentials(cfg.earth_engine_project)
    if not ok:
        return {
            "status": "auth_required",
            "message": message,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "records_generated": 0,
        }
    raise AuthenticationError(
        "Earth Engine district reduction requires authenticated GEE session and seeded district polygons."
    )
