from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings, get_data_engine_settings
from data_engine.features.feature_builder import safe_percentage_change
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
from data_engine.geospatial.spatial_mapping import TAMIL_NADU_MAJOR_PORTS
from data_engine.temporal.temporal_alignment import ALIGNMENT_VERSION, align_period_key, passes_as_of_filter


def _load_local_port_observations(settings: DataEngineSettings) -> list[dict[str, Any]]:
    ports_dir = settings.storage_root_path / "processed" / "ports"
    if not ports_dir.exists():
        return []
    seen: set[tuple[Any, ...]] = set()
    rows: list[dict[str, Any]] = []
    for fpath in sorted(ports_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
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


def run_port_feature_pipeline(
    *,
    as_of_date: date | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Generate physical port-level cargo features (never misattributed to district GDP)."""
    cfg = settings or get_data_engine_settings()
    raw_obs = _load_local_port_observations(cfg)

    port_totals = [
        o
        for o in raw_obs
        if o.get("metric") == "port_cargo_handled"
        and (o.get("metadata") or {}).get("traffic_type") == "Total"
    ]
    port_totals.sort(key=lambda o: (str(o["geo_code"]), str(o["period_start"])))

    spec_cargo = FEATURE_REGISTRY["PORT_MONTHLY_CARGO"]
    spec_mom = FEATURE_REGISTRY["PORT_CARGO_MOM_CHANGE"]
    records: list[GeneratedFeatureRecord] = []
    prev_by_port: dict[str, float | None] = {}

    for obs in port_totals:
        p_start = date.fromisoformat(str(obs["period_start"]))
        p_end = date.fromisoformat(str(obs["period_end"]))
        if not passes_as_of_filter(period_end=p_end, published_at=None, as_of_date=as_of_date):
            continue
        geo_code = str(obs["geo_code"])
        aligned_label, _, _ = align_period_key(p_start, "monthly")
        val = float(obs["value"]) if obs.get("value") is not None else None

        port_attr = TAMIL_NADU_MAJOR_PORTS.get(geo_code)
        extra_meta = {
            "revision_status": obs.get("revision_status"),
            "host_state_code": port_attr.host_state_code if port_attr else None,
            "catchment_scope": port_attr.catchment_scope if port_attr else "port_terminal",
        }

        validation = validate_feature_value(
            spec=spec_cargo,
            geo_type=str(obs["geo_type"]),
            value=val,
            availability_status="AVAILABLE" if val is not None else "MISSING",
            coverage_percentage=100.0 if val is not None else 0.0,
            unit=str(obs["unit"]),
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="PORT_MONTHLY_CARGO",
                geo_code=geo_code,
                geo_name=str(obs["geo_name"]),
                geo_type=str(obs["geo_type"]),
                period_start=p_start,
                period_end=p_end,
                original_frequency="monthly",
                aligned_period=aligned_label,
                alignment_method="exact_period_match",
                alignment_version=ALIGNMENT_VERSION,
                availability_status="AVAILABLE" if val is not None else "MISSING",
                value=val,
                unit=str(obs["unit"]),
                coverage_percentage=100.0 if val is not None else 0.0,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=[str(obs["id"])] if obs.get("id") else [],
                source_snapshot_ids=[str(obs["raw_asset_id"])] if obs.get("raw_asset_id") else [],
                transformation="identity",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status=str(obs.get("quality_status", "ACCEPTED_WITH_WARNINGS")),
                metadata=extra_meta,
            )
        )

        prev_val = prev_by_port.get(geo_code)
        if prev_val is not None:
            mom_val, mom_err = safe_percentage_change(val, prev_val)
            mom_val_rep = validate_feature_value(
                spec=spec_mom,
                geo_type=str(obs["geo_type"]),
                value=mom_val,
                availability_status="AVAILABLE" if mom_val is not None else "MISSING",
                coverage_percentage=100.0 if mom_val is not None else 0.0,
                unit="Percent",
                transformation_error=mom_err,
            )
            records.append(
                GeneratedFeatureRecord(
                    feature_code="PORT_CARGO_MOM_CHANGE",
                    geo_code=geo_code,
                    geo_name=str(obs["geo_name"]),
                    geo_type=str(obs["geo_type"]),
                    period_start=p_start,
                    period_end=p_end,
                    original_frequency="monthly",
                    aligned_period=aligned_label,
                    alignment_method="exact_period_match",
                    alignment_version=ALIGNMENT_VERSION,
                    availability_status="AVAILABLE" if mom_val is not None else "MISSING",
                    value=mom_val,
                    unit="Percent",
                    coverage_percentage=100.0 if mom_val is not None else 0.0,
                    feature_version=CURRENT_FEATURE_VERSION,
                    validation=mom_val_rep,
                    source_observation_ids=[str(obs["id"])] if obs.get("id") else [],
                    source_snapshot_ids=[str(obs["raw_asset_id"])] if obs.get("raw_asset_id") else [],
                    transformation="pct_change_mom",
                    transformation_version=TRANSFORMATION_VERSION,
                    input_quality_status=str(obs.get("quality_status", "ACCEPTED_WITH_WARNINGS")),
                    metadata=extra_meta,
                )
            )
        prev_by_port[geo_code] = val

    manager = FeaturePersistenceManager(settings=cfg, db=db)
    return manager.persist_batch(
        run_type="port_features",
        source_dataset="major_ports_monthly_cargo",
        records=records,
        dry_run=dry_run,
    )
