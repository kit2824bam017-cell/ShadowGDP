from __future__ import annotations

import json
from collections import defaultdict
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
from data_engine.temporal.temporal_alignment import ALIGNMENT_VERSION, align_period_key, passes_as_of_filter


def _load_local_mospi_observations(settings: DataEngineSettings) -> list[dict[str, Any]]:
    mospi_dir = settings.storage_root_path / "processed" / "mospi"
    if not mospi_dir.exists():
        return []
    seen: set[tuple[Any, ...]] = set()
    rows: list[dict[str, Any]] = []
    for fpath in sorted(mospi_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        for line in fpath.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            k = (
                row.get("dataset_code"),
                row.get("geo_code"),
                row.get("metric"),
                row.get("period_start"),
                row.get("period_end"),
                row.get("vintage"),
                row.get("dimension_key"),
            )
            if k not in seen:
                seen.add(k)
                rows.append(row)
    return rows


def run_official_indicator_pipeline(
    *,
    as_of_date: date | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Generate versioned MoSPI features preserving base year, price basis, and original frequency."""
    cfg = settings or get_data_engine_settings()
    raw_obs = _load_local_mospi_observations(cfg)

    records: list[GeneratedFeatureRecord] = []

    # 1. IIP General Index (monthly, Base 2011-12)
    spec_iip = FEATURE_REGISTRY["MOSPI_IIP_GENERAL_INDEX"]
    for obs in raw_obs:
        if obs.get("metric") != "iip_index":
            continue
        meta = obs.get("metadata") or {}
        if meta.get("base_year") != "2011-12" or meta.get("category") != "General":
            continue
        p_start = date.fromisoformat(str(obs["period_start"]))
        p_end = date.fromisoformat(str(obs["period_end"]))
        if not passes_as_of_filter(period_end=p_end, published_at=None, as_of_date=as_of_date):
            continue
        aligned_label, _, _ = align_period_key(p_start, "monthly")
        val = float(obs["value"]) if obs.get("value") is not None else None
        validation = validate_feature_value(
            spec=spec_iip,
            geo_type="country",
            value=val,
            availability_status="AVAILABLE" if val is not None else "MISSING",
            coverage_percentage=100.0,
            unit=str(obs["unit"]),
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="MOSPI_IIP_GENERAL_INDEX",
                geo_code="IND",
                geo_name="India",
                geo_type="country",
                period_start=p_start,
                period_end=p_end,
                original_frequency="monthly",
                aligned_period=aligned_label,
                alignment_method="exact_period_match",
                alignment_version=ALIGNMENT_VERSION,
                availability_status="AVAILABLE" if val is not None else "MISSING",
                value=val,
                unit=str(obs["unit"]),
                coverage_percentage=100.0,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=[str(obs["id"])] if obs.get("id") else [],
                source_snapshot_ids=[str(obs["raw_asset_id"])] if obs.get("raw_asset_id") else [],
                transformation="identity",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status=str(obs.get("quality_status", "ACCEPTED")),
                metadata={"base_year": meta.get("base_year"), "category": "General"},
            )
        )

    # 2. Quarterly NAS GVA & GDP (Base 2022-23, Constant Price — NEVER interpolated to monthly)
    gva_by_quarter: dict[tuple[date, date], list[dict[str, Any]]] = defaultdict(list)
    gdp_by_quarter: dict[tuple[date, date], list[dict[str, Any]]] = defaultdict(list)

    for obs in raw_obs:
        meta = obs.get("metadata") or {}
        if meta.get("base_year") != "2022-23" or meta.get("price_basis") != "constant":
            continue
        p_start = date.fromisoformat(str(obs["period_start"]))
        p_end = date.fromisoformat(str(obs["period_end"]))
        if not passes_as_of_filter(period_end=p_end, published_at=None, as_of_date=as_of_date):
            continue
        if obs.get("metric") == "mospi_nas_gva_constant" and obs.get("value") is not None:
            gva_by_quarter[(p_start, p_end)].append(obs)
        elif obs.get("metric") == "mospi_nas_gdp_constant" and obs.get("value") is not None:
            gdp_by_quarter[(p_start, p_end)].append(obs)

    spec_gva = FEATURE_REGISTRY["MOSPI_GVA_QUARTERLY_CONSTANT"]
    for (p_start, p_end), items in sorted(gva_by_quarter.items()):
        total_gva = round(sum(float(it["value"]) for it in items), 2)
        aligned_label, _, _ = align_period_key(p_start, "quarterly")
        validation = validate_feature_value(
            spec=spec_gva,
            geo_type="country",
            value=total_gva,
            availability_status="AVAILABLE",
            coverage_percentage=100.0,
            unit="INR_Crore",
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="MOSPI_GVA_QUARTERLY_CONSTANT",
                geo_code="IND",
                geo_name="India",
                geo_type="country",
                period_start=p_start,
                period_end=p_end,
                original_frequency="quarterly",
                aligned_period=aligned_label,
                alignment_method="exact_quarter_sum_industries",
                alignment_version=ALIGNMENT_VERSION,
                availability_status="AVAILABLE",
                value=total_gva,
                unit="INR_Crore",
                coverage_percentage=100.0,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=[str(it["id"]) for it in items if it.get("id")],
                source_snapshot_ids=[str(items[0]["raw_asset_id"])] if items[0].get("raw_asset_id") else [],
                transformation="sum_industries",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status="ACCEPTED",
                metadata={"base_year": "2022-23", "price_basis": "constant", "industries_summed": len(items)},
            )
        )

    spec_gdp = FEATURE_REGISTRY["MOSPI_GDP_QUARTERLY_CONSTANT"]
    for (p_start, p_end), items in sorted(gdp_by_quarter.items()):
        gdp_val = float(items[0]["value"])
        aligned_label, _, _ = align_period_key(p_start, "quarterly")
        validation = validate_feature_value(
            spec=spec_gdp,
            geo_type="country",
            value=gdp_val,
            availability_status="AVAILABLE",
            coverage_percentage=100.0,
            unit="INR_Crore",
        )
        records.append(
            GeneratedFeatureRecord(
                feature_code="MOSPI_GDP_QUARTERLY_CONSTANT",
                geo_code="IND",
                geo_name="India",
                geo_type="country",
                period_start=p_start,
                period_end=p_end,
                original_frequency="quarterly",
                aligned_period=aligned_label,
                alignment_method="exact_period_match",
                alignment_version=ALIGNMENT_VERSION,
                availability_status="AVAILABLE",
                value=gdp_val,
                unit="INR_Crore",
                coverage_percentage=100.0,
                feature_version=CURRENT_FEATURE_VERSION,
                validation=validation,
                source_observation_ids=[str(items[0]["id"])] if items[0].get("id") else [],
                source_snapshot_ids=[str(items[0]["raw_asset_id"])] if items[0].get("raw_asset_id") else [],
                transformation="identity",
                transformation_version=TRANSFORMATION_VERSION,
                input_quality_status="ACCEPTED",
                metadata={"base_year": "2022-23", "price_basis": "constant"},
            )
        )

    manager = FeaturePersistenceManager(settings=cfg, db=db)
    return manager.persist_batch(
        run_type="official_indicator_features",
        source_dataset="mospi_nas_iip",
        records=records,
        dry_run=dry_run,
    )
