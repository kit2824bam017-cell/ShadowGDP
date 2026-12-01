from __future__ import annotations

import json
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.db.session import check_database_health, get_session_factory  # noqa: E402
from app.models.features import (  # noqa: E402
    FeatureDefinition,
    FeatureLineage,
    FeatureObservation,
    FeatureQualityCheck,
    GeospatialProcessingRun,
)
from app.models.geo import GeoUnit  # noqa: E402
from app.schemas.geospatial import (  # noqa: E402
    BoundaryCollectionResponse,
    FeatureDefinitionRead,
    FeatureObservationRead,
    FeatureObservationsListResponse,
    FeatureQualityCheckRead,
    FeatureQualitySummaryResponse,
    GeoHierarchyItem,
    GeographyCoverageResponse,
    GeographyListResponse,
    GeospatialRunRead,
    GeospatialRunsResponse,
    JobEnqueuedResponse,
)
from data_engine.core.config import get_data_engine_settings  # noqa: E402
from data_engine.features.feature_registry import FEATURE_REGISTRY  # noqa: E402
from data_engine.geospatial.boundary_loader import BoundaryLoader  # noqa: E402
from data_engine.pipelines.viirs_feature_pipeline import run_viirs_feature_pipeline  # noqa: E402

_ACTIVE_GEOSPATIAL_JOBS: dict[str, dict[str, Any]] = {}


def _is_db_usable(db: Session | None) -> bool:
    if db is not None and db.bind is not None and db.bind.dialect.name == "sqlite":
        return True
    health = check_database_health()
    return health.connected and health.schema_initialized


def _load_local_boundary_geojson() -> dict[str, Any] | None:
    path = (
        get_data_engine_settings().storage_root_path
        / "processed"
        / "boundaries"
        / "tamil_nadu_pilot_boundaries.geojson"
    )
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def list_geography_units(
    db: Session | None,
    *,
    level: str,
    state_code: str | None = None,
    search: str | None = None,
) -> GeographyListResponse:
    db_connected = _is_db_usable(db)

    if db_connected and db is not None:
        try:
            stmt = select(GeoUnit).where(
                (GeoUnit.level == level) | (GeoUnit.geo_type == level)
            )
            if state_code:
                stmt = stmt.where(GeoUnit.state_code == state_code)
            if search:
                stmt = stmt.where(GeoUnit.name.ilike(f"%{search}%"))
            rows = db.scalars(stmt.order_by(GeoUnit.name.asc())).all()
            if rows:
                items = [
                    GeoHierarchyItem(
                        id=str(r.id),
                        code=r.code,
                        name=r.name,
                        normalized_name=r.normalized_name,
                        level=r.level or r.geo_type,
                        country_code=r.country_code,
                        state_code=r.state_code,
                        district_code=r.district_code,
                        area_sq_km=r.area_sq_km,
                        boundary_source=r.boundary_source,
                        boundary_vintage=r.boundary_vintage,
                        boundary_version=r.boundary_version,
                    )
                    for r in rows
                ]
                return GeographyListResponse(items=items, total=len(items), db_connected=True)
        except SQLAlchemyError:
            db_connected = False

    gj = _load_local_boundary_geojson()
    if gj is None:
        return GeographyListResponse(items=[], total=0, db_connected=db_connected)

    items: list[GeoHierarchyItem] = []
    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        if props.get("level") != level:
            continue
        if state_code and props.get("state_code") != state_code:
            continue
        if search and search.lower() not in str(props.get("name", "")).lower():
            continue
        items.append(
            GeoHierarchyItem(
                code=props["code"],
                name=props["name"],
                normalized_name=props.get("normalized_name"),
                level=props["level"],
                parent_code=props.get("parent_code"),
                country_code=props.get("country_code"),
                state_code=props.get("state_code"),
                district_code=props.get("district_code"),
                area_sq_km=props.get("area_sq_km"),
                centroid=props.get("centroid"),
                boundary_source=props.get("boundary_source"),
                boundary_vintage=props.get("boundary_vintage"),
                boundary_version=props.get("boundary_version"),
            )
        )
    items.sort(key=lambda x: x.name)
    return GeographyListResponse(items=items, total=len(items), db_connected=db_connected)


def get_boundaries_geojson(
    db: Session | None,
    *,
    level: str | None = None,
    state_code: str | None = None,
) -> BoundaryCollectionResponse:
    db_connected = _is_db_usable(db)
    gj = _load_local_boundary_geojson()
    if gj is None:
        return BoundaryCollectionResponse(
            metadata={"message": "No boundary dataset imported yet."},
            features=[],
            db_connected=db_connected,
        )

    features = []
    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        if level and props.get("level") != level:
            continue
        if state_code and props.get("state_code") != state_code:
            continue
        features.append(feat)

    return BoundaryCollectionResponse(
        metadata=gj.get("metadata") or {},
        features=features,
        db_connected=db_connected,
    )


def get_geography_coverage(db: Session | None) -> GeographyCoverageResponse:
    countries = list_geography_units(db, level="country")
    states = list_geography_units(db, level="state")
    districts = list_geography_units(db, level="district")
    tn_districts = [d for d in districts.items if d.state_code == "IND-TN"]
    gj = _load_local_boundary_geojson()
    meta = (gj or {}).get("metadata") or {}
    return GeographyCoverageResponse(
        countries=countries.total,
        states=states.total,
        districts=districts.total,
        tamil_nadu_districts=len(tn_districts),
        boundary_vintage=meta.get("vintage"),
        boundary_source=meta.get("source_name"),
        db_connected=countries.db_connected,
    )


def list_geospatial_runs(db: Session | None, limit: int = 30) -> GeospatialRunsResponse:
    db_connected = _is_db_usable(db)

    if db_connected and db is not None:
        try:
            rows = db.scalars(
                select(GeospatialProcessingRun)
                .order_by(GeospatialProcessingRun.started_at.desc())
                .limit(limit)
            ).all()
            if rows:
                items = [
                    GeospatialRunRead(
                        id=str(r.id),
                        processing_type=r.processing_type,
                        source_dataset=r.source_dataset,
                        boundary_version=r.boundary_version,
                        start_period=r.start_period,
                        end_period=r.end_period,
                        status=r.status,
                        metrics=r.metrics or {},
                        error_details=r.error_details,
                        started_at=r.started_at,
                        completed_at=r.completed_at,
                    )
                    for r in rows
                ]
                return GeospatialRunsResponse(items=items, total=len(items), db_connected=True)
        except SQLAlchemyError:
            db_connected = False

    runs_dir = get_data_engine_settings().storage_root_path / "manifests" / "geospatial_runs"
    items: list[GeospatialRunRead] = []
    if runs_dir.exists():
        for path in sorted(runs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                items.append(
                    GeospatialRunRead(
                        id=raw["id"],
                        processing_type=raw["processing_type"],
                        source_dataset=raw["source_dataset"],
                        status=raw["status"],
                        metrics=raw.get("metrics") or {},
                        started_at=datetime.fromisoformat(raw["started_at"]),
                        completed_at=datetime.fromisoformat(raw["completed_at"])
                        if raw.get("completed_at")
                        else None,
                    )
                )
            except Exception:
                continue
    return GeospatialRunsResponse(items=items, total=len(items), db_connected=db_connected)


def enqueue_boundary_import(
    background_tasks: BackgroundTasks,
    *,
    simplified: bool = True,
    dry_run: bool = False,
) -> JobEnqueuedResponse:
    job_id = str(uuid.uuid4())

    def _task() -> None:
        health = check_database_health()
        db = get_session_factory()() if (health.connected and health.schema_initialized) else None
        try:
            rep = BoundaryLoader(db=db).import_geoboundaries_pilot(
                simplified=simplified, dry_run=dry_run
            )
            _ACTIVE_GEOSPATIAL_JOBS[job_id] = {
                "status": "completed",
                "accepted": rep.accepted,
                "repaired": rep.repaired,
            }
        except Exception as exc:
            _ACTIVE_GEOSPATIAL_JOBS[job_id] = {"status": "failed", "error": str(exc)}
        finally:
            if db is not None:
                db.close()

    _ACTIVE_GEOSPATIAL_JOBS[job_id] = {"status": "queued"}
    background_tasks.add_task(_task)
    return JobEnqueuedResponse(
        job_id=job_id,
        processing_type="boundary_import",
        status="queued",
        message="Enqueued boundary import job.",
    )


def enqueue_viirs_processing(
    background_tasks: BackgroundTasks,
    *,
    start_date: date,
    end_date: date,
    dry_run: bool = False,
) -> JobEnqueuedResponse:
    job_id = str(uuid.uuid4())

    def _task() -> None:
        health = check_database_health()
        db = get_session_factory()() if (health.connected and health.schema_initialized) else None
        try:
            res = run_viirs_feature_pipeline(
                start_date=start_date, end_date=end_date, db=db, dry_run=dry_run
            )
            _ACTIVE_GEOSPATIAL_JOBS[job_id] = res
        except Exception as exc:
            _ACTIVE_GEOSPATIAL_JOBS[job_id] = {"status": "failed", "error": str(exc)}
        finally:
            if db is not None:
                db.close()

    _ACTIVE_GEOSPATIAL_JOBS[job_id] = {"status": "queued"}
    background_tasks.add_task(_task)
    return JobEnqueuedResponse(
        job_id=job_id,
        processing_type="viirs_district_processing",
        status="queued",
        message=f"Enqueued VIIRS district processing ({start_date}..{end_date}).",
    )


def list_feature_definitions() -> list[FeatureDefinitionRead]:
    return [
        FeatureDefinitionRead(
            feature_code=s.feature_code,
            name=s.name,
            description=s.description,
            source_dataset=s.source_dataset,
            source_indicator=s.source_indicator,
            unit=s.unit,
            spatial_resolution=s.spatial_resolution,
            temporal_resolution=s.temporal_resolution,
            aggregation_method=s.aggregation_method,
            transformation=s.transformation,
            version=s.version,
            is_active=s.is_active,
            configuration=s.configuration,
        )
        for s in FEATURE_REGISTRY.values()
    ]


def _load_local_feature_rows() -> list[dict[str, Any]]:
    feat_dir = get_data_engine_settings().storage_root_path / "processed" / "features"
    rows: list[dict[str, Any]] = []
    if not feat_dir.exists():
        return rows
    for path in sorted(feat_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def list_feature_observations(
    db: Session | None,
    *,
    feature_code: str | None = None,
    geo_code: str | None = None,
    geo_type: str | None = None,
    frequency: str | None = None,
    quality_status: str | None = None,
    start_period: date | None = None,
    end_period: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> FeatureObservationsListResponse:
    db_connected = _is_db_usable(db)

    if db_connected and db is not None:
        try:
            stmt = (
                select(FeatureObservation, FeatureDefinition, GeoUnit)
                .join(
                    FeatureDefinition,
                    FeatureObservation.feature_definition_id == FeatureDefinition.id,
                )
                .join(GeoUnit, FeatureObservation.geo_unit_id == GeoUnit.id)
            )
            if feature_code:
                stmt = stmt.where(FeatureDefinition.feature_code == feature_code)
            if geo_code:
                stmt = stmt.where(GeoUnit.code == geo_code)
            if geo_type:
                stmt = stmt.where((GeoUnit.level == geo_type) | (GeoUnit.geo_type == geo_type))
            if frequency:
                stmt = stmt.where(FeatureObservation.original_frequency == frequency)
            if quality_status:
                stmt = stmt.where(FeatureObservation.quality_status == quality_status)
            if start_period:
                stmt = stmt.where(FeatureObservation.period_end >= start_period)
            if end_period:
                stmt = stmt.where(FeatureObservation.period_start <= end_period)

            rows = db.execute(
                stmt.order_by(FeatureObservation.period_end.desc())
            ).all()
            if rows:
                total = len(rows)
                sliced = rows[offset : offset + limit]
                items = [
                    FeatureObservationRead(
                        id=str(fo.id),
                        feature_code=fd.feature_code,
                        geo_code=gu.code,
                        geo_name=gu.name,
                        geo_type=gu.level or gu.geo_type,
                        period_start=fo.period_start,
                        period_end=fo.period_end,
                        original_frequency=fo.original_frequency,
                        aligned_period=fo.aligned_period,
                        alignment_method=fo.alignment_method,
                        alignment_version=fo.alignment_version,
                        availability_status=fo.availability_status,
                        value=fo.value,
                        unit=fo.unit,
                        quality_status=fo.quality_status,
                        coverage_percentage=fo.coverage_percentage,
                        feature_version=fo.feature_version,
                        metadata=fo.extra_metadata or {},
                    )
                    for fo, fd, gu in sliced
                ]
                return FeatureObservationsListResponse(
                    items=items, total=total, limit=limit, offset=offset, db_connected=True
                )
        except SQLAlchemyError:
            db_connected = False

    local_rows = _load_local_feature_rows()
    filtered: list[FeatureObservationRead] = []
    for raw in local_rows:
        if feature_code and raw.get("feature_code") != feature_code:
            continue
        if geo_code and raw.get("geo_code") != geo_code:
            continue
        if geo_type and raw.get("geo_type") != geo_type:
            continue
        if frequency and raw.get("original_frequency") != frequency:
            continue
        if quality_status and raw.get("quality_status") != quality_status:
            continue
        p_start = date.fromisoformat(raw["period_start"])
        p_end = date.fromisoformat(raw["period_end"])
        if start_period and p_end < start_period:
            continue
        if end_period and p_start > end_period:
            continue
        filtered.append(
            FeatureObservationRead(
                id=raw["id"],
                feature_code=raw["feature_code"],
                geo_code=raw["geo_code"],
                geo_name=raw["geo_name"],
                geo_type=raw["geo_type"],
                period_start=p_start,
                period_end=p_end,
                original_frequency=raw["original_frequency"],
                aligned_period=raw["aligned_period"],
                alignment_method=raw["alignment_method"],
                alignment_version=raw["alignment_version"],
                availability_status=raw["availability_status"],
                value=raw.get("value"),
                unit=raw["unit"],
                quality_status=raw["quality_status"],
                coverage_percentage=raw.get("coverage_percentage"),
                feature_version=raw["feature_version"],
                metadata=raw.get("metadata") or {},
            )
        )

    total = len(filtered)
    return FeatureObservationsListResponse(
        items=filtered[offset : offset + limit],
        total=total,
        limit=limit,
        offset=offset,
        db_connected=db_connected,
    )


def get_district_detail(db: Session | None, district_id: str) -> GeoHierarchyItem | None:
    districts = list_geography_units(db, level="district")
    for item in districts.items:
        if item.id == district_id or item.code == district_id:
            return item
    return None


def get_geospatial_run_detail(db: Session | None, run_id: str) -> GeospatialRunRead | None:
    runs = list_geospatial_runs(db, limit=200)
    return next((r for r in runs.items if r.id == run_id), None)


def get_feature_observation_detail(
    db: Session | None, observation_id: str
) -> FeatureObservationRead | None:
    obs_list = list_feature_observations(db, limit=1000, offset=0)
    return next((o for o in obs_list.items if o.id == observation_id), None)


def get_available_periods(
    db: Session | None,
    *,
    feature_code: str | None = None,
    geo_code: str | None = None,
) -> dict[str, Any]:
    obs_list = list_feature_observations(
        db, feature_code=feature_code, geo_code=geo_code, limit=1000, offset=0
    )
    periods = sorted(
        {
            (
                o.aligned_period,
                o.original_frequency,
                o.period_start.isoformat(),
                o.period_end.isoformat(),
            )
            for o in obs_list.items
        }
    )
    return {
        "total": len(periods),
        "periods": [
            {
                "aligned_period": p[0],
                "original_frequency": p[1],
                "period_start": p[2],
                "period_end": p[3],
            }
            for p in periods
        ],
        "db_connected": obs_list.db_connected,
    }


def get_viirs_coverage_and_aggregates(
    db: Session | None, *, limit: int = 100
) -> dict[str, Any]:
    viirs_obs = list_feature_observations(
        db, feature_code="VIIRS_NTL_MEAN", limit=limit, offset=0
    )
    valid_count = sum(1 for o in viirs_obs.items if o.availability_status == "AVAILABLE")
    return {
        "source": "nasa_viirs",
        "status": "AVAILABLE" if viirs_obs.items else "UNAVAILABLE",
        "reason": None
        if viirs_obs.items
        else "Google Earth Engine authentication is required to run real VNP46A2 raster extraction for Tamil Nadu districts.",
        "total_district_observations": viirs_obs.total,
        "valid_observations": valid_count,
        "items": [o.model_dump(mode="json") for o in viirs_obs.items],
        "db_connected": viirs_obs.db_connected,
    }


def get_feature_lineage(db: Session | None, observation_id: str) -> dict[str, Any] | None:
    if _is_db_usable(db) and db is not None:
        try:
            obs = db.scalar(
                select(FeatureObservation).where(
                    FeatureObservation.id == uuid.UUID(observation_id)
                )
            )
            if obs is not None:
                fd = db.get(FeatureDefinition, obs.feature_definition_id)
                gu = db.get(GeoUnit, obs.geo_unit_id)
                lin = db.scalars(
                    select(FeatureLineage).where(
                        FeatureLineage.feature_observation_id == obs.id
                    )
                ).first()
                checks = db.scalars(
                    select(FeatureQualityCheck).where(
                        FeatureQualityCheck.feature_observation_id == obs.id
                    )
                ).all()
                lin_extra = (lin.extra_metadata or {}) if lin else {}
                return {
                    "feature_observation_id": str(obs.id),
                    "feature_code": fd.feature_code if fd else None,
                    "geo_code": gu.code if gu else None,
                    "period_start": obs.period_start.isoformat(),
                    "period_end": obs.period_end.isoformat(),
                    "lineage": {
                        "source_dataset": lin_extra.get("source_dataset")
                        or (fd.source_dataset if fd else None),
                        "source_observation_ids": lin_extra.get(
                            "all_source_observation_ids", []
                        ),
                        "source_file_hashes": lin_extra.get("source_snapshot_ids", []),
                        "geospatial_run_id": str(obs.processing_run_id)
                        if obs.processing_run_id
                        else None,
                        "boundary_version": gu.boundary_version if gu else None,
                        "transformation_steps": lin_extra.get(
                            "transformation_steps",
                            [lin.transformation] if lin else [],
                        ),
                        "transformation_version": lin.transformation_version
                        if lin
                        else None,
                    },
                    "quality_checks": [
                        {
                            "check_name": c.check_name,
                            "status": c.status,
                            "severity": c.severity,
                            "actual_value": c.actual_value,
                            "expected_value": c.expected_value,
                            "message": c.message,
                        }
                        for c in checks
                    ],
                }
        except (SQLAlchemyError, ValueError):
            pass

    local_rows = _load_local_feature_rows()
    match = next((r for r in local_rows if r.get("id") == observation_id), None)
    if match is not None:
        return {
            "feature_observation_id": observation_id,
            "feature_code": match["feature_code"],
            "geo_code": match["geo_code"],
            "period_start": match["period_start"],
            "period_end": match["period_end"],
            "lineage": match.get("lineage") or {},
            "quality_checks": match.get("quality_checks") or [],
        }
    return None


def get_feature_quality_summary(db: Session | None) -> FeatureQualitySummaryResponse:
    obs_list = list_feature_observations(db, limit=1000, offset=0)
    by_feat: dict[str, dict[str, Any]] = {}
    pass_c = warn_c = fail_c = not_eval_c = 0

    for item in obs_list.items:
        bucket = by_feat.setdefault(
            item.feature_code,
            {"feature_code": item.feature_code, "total": 0, "PASS": 0, "WARNING": 0, "FAIL": 0},
        )
        bucket["total"] += 1
        if item.quality_status == "PASS":
            pass_c += 1
            bucket["PASS"] += 1
        elif item.quality_status == "WARNING":
            warn_c += 1
            bucket["WARNING"] += 1
        elif item.quality_status == "FAIL":
            fail_c += 1
            bucket["FAIL"] += 1
        else:
            not_eval_c += 1

    return FeatureQualitySummaryResponse(
        total_observations=obs_list.total,
        pass_count=pass_c,
        warning_count=warn_c,
        fail_count=fail_c,
        not_evaluated_count=not_eval_c,
        by_feature=list(by_feat.values()),
        db_connected=obs_list.db_connected,
    )


def list_feature_quality_checks(
    db: Session | None,
    *,
    geo_code: str | None = None,
    feature_code: str | None = None,
) -> list[FeatureQualityCheckRead]:
    local_rows = _load_local_feature_rows()
    out: list[FeatureQualityCheckRead] = []
    for r in local_rows:
        if geo_code and r.get("geo_code") != geo_code:
            continue
        if feature_code and r.get("feature_code") != feature_code:
            continue
        for chk in r.get("quality_checks") or []:
            out.append(FeatureQualityCheckRead(**chk))
    return out[:200]
