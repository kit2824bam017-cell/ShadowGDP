from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings, get_data_engine_settings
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
from data_engine.temporal.frequency_conversion import aggregate_daily_observations_to_monthly
from data_engine.temporal.temporal_alignment import ALIGNMENT_VERSION, align_period_key, passes_as_of_filter


def _load_local_cea_observations(settings: DataEngineSettings) -> list[dict[str, Any]]:
    cea_dir = settings.storage_root_path / "processed" / "cea"
    if not cea_dir.exists():
        return []
    seen: set[tuple[Any, ...]] = set()
    rows: list[dict[str, Any]] = []
    for fpath in sorted(cea_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        for line in fpath.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            k = (
                row.get("geo_code"),
                row.get("metric"),
                row.get("period_start"),
                row.get("period_end"),
                row.get("dimension_key"),
            )
            if k not in seen:
                seen.add(k)
                rows.append(row)
    return rows


def run_electricity_feature_pipeline(
    *,
    as_of_date: date | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Generate state/region-level electricity features from real CEA observations."""
    cfg = settings or get_data_engine_settings()
    raw_obs = _load_local_cea_observations(cfg)

    total_daily = [
        o
        for o in raw_obs
        if o.get("metric") == "electricity_generation_daily"
        and o.get("dimension_key") == "sector=ALL|fuel=ALL"
    ]
    total_cap = [
        o
        for o in raw_obs
        if o.get("metric") == "electricity_monitored_capacity"
        and o.get("dimension_key") == "sector=ALL|fuel=ALL"
    ]

    records: list[GeneratedFeatureRecord] = []

    # 1. Preserve daily state/region generation directly (never distribute state -> district)
    spec_daily = FEATURE_REGISTRY["CEA_ENERGY_GENERATION"]
    for obs in total_daily:
        p_start = date.fromisoformat(str(obs["period_start"]))
        p_end = date.fromisoformat(str(obs["period_end"]))
        if not passes_as_of_filter(period_end=p_end, published_at=None, as_of_date=as_of_date):
            continue
        aligned_label, _, _ = align_period_key(p_start, "daily")
        val = obs.get("value")
        val_f = float(val) if val is not None else None
        validation = validate_feature_value(
            spec=spec_daily,
            geo_type=str(obs["geo_type"]),
            value=val_f,
            availability_status="AVAILABLE" if val_f is not None else "MISSING",
            coverage_percentage=100.0 if val_f is not None else 0.0,
            unit=str(obs["unit"]),
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="CEA_ENERGY_GENERATION",
                geo_code=str(obs["geo_code"]),
                geo_name=str(obs["geo_name"]),
                geo_type=str(obs["geo_type"]),
                period_start=p_start,
                period_end=p_end,
                original_frequency="daily",
                aligned_period=aligned_label,
                alignment_method="exact_period_match",
                alignment_version=ALIGNMENT_VERSION,
                availability_status="AVAILABLE" if val_f is not None else "MISSING",
                value=val_f,
                unit=str(obs["unit"]),
                coverage_percentage=100.0 if val_f is not None else 0.0,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=[str(obs["id"])] if obs.get("id") else [],
                source_snapshot_ids=[str(obs["raw_asset_id"])] if obs.get("raw_asset_id") else [],
                transformation="identity",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status=str(obs.get("quality_status", "ACCEPTED")),
            )
        )

    # 2. Monthly aggregates with explicit observed-day coverage percentage
    spec_monthly = FEATURE_REGISTRY["CEA_ENERGY_GENERATION_MONTHLY"]
    for agg in aggregate_daily_observations_to_monthly(
        total_daily, agg_method="sum", min_coverage_pct=0.0, as_of_date=as_of_date
    ):
        validation = validate_feature_value(
            spec=spec_monthly,
            geo_type=agg.geo_type,
            value=agg.value,
            availability_status=agg.availability_status,
            coverage_percentage=agg.coverage_percentage,
            unit=agg.unit,
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="CEA_ENERGY_GENERATION_MONTHLY",
                geo_code=agg.geo_code,
                geo_name=agg.geo_name,
                geo_type=agg.geo_type,
                period_start=agg.aligned_period_start,
                period_end=agg.aligned_period_end,
                original_frequency="daily",
                aligned_period=agg.aligned_period,
                alignment_method=agg.alignment_method,
                alignment_version=agg.alignment_version,
                availability_status=agg.availability_status,
                value=agg.value,
                unit=agg.unit,
                coverage_percentage=agg.coverage_percentage,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=agg.metadata.get("source_observation_ids", []),
                source_snapshot_ids=[agg.source_snapshot_id] if agg.source_snapshot_id else [],
                transformation="sum",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status=agg.input_quality_status,
                metadata=agg.metadata,
            )
        )

    # 3. Monitored capacity
    spec_cap = FEATURE_REGISTRY["CEA_MONITORED_CAPACITY"]
    for agg in aggregate_daily_observations_to_monthly(
        total_cap, agg_method="mean", min_coverage_pct=0.0, as_of_date=as_of_date
    ):
        validation = validate_feature_value(
            spec=spec_cap,
            geo_type=agg.geo_type,
            value=agg.value,
            availability_status=agg.availability_status,
            coverage_percentage=agg.coverage_percentage,
            unit=agg.unit,
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="CEA_MONITORED_CAPACITY",
                geo_code=agg.geo_code,
                geo_name=agg.geo_name,
                geo_type=agg.geo_type,
                period_start=agg.aligned_period_start,
                period_end=agg.aligned_period_end,
                original_frequency="daily",
                aligned_period=agg.aligned_period,
                alignment_method=agg.alignment_method,
                alignment_version=agg.alignment_version,
                availability_status=agg.availability_status,
                value=agg.value,
                unit=agg.unit,
                coverage_percentage=agg.coverage_percentage,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=agg.metadata.get("source_observation_ids", []),
                source_snapshot_ids=[agg.source_snapshot_id] if agg.source_snapshot_id else [],
                transformation="mean",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status=agg.input_quality_status,
                metadata=agg.metadata,
            )
        )

    manager = FeaturePersistenceManager(settings=cfg, db=db)
    return manager.persist_batch(
        run_type="electricity_features",
        source_dataset="daily_generation_dgr2",
        records=records,
        dry_run=dry_run,
    )
