from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.db.session import check_database_health  # noqa: E402
from app.models.geo import GeoUnit  # noqa: E402
from app.models.observation import DataQualityCheck, Observation  # noqa: E402
from app.models.source import DataSource, IngestionRun  # noqa: E402
from app.schemas.observations import (  # noqa: E402
    DataCoverageItem,
    DataCoverageResponse,
    DataQualityCheckRead,
    DataQualitySummaryResponse,
    ObservationRead,
    ObservationsListResponse,
)
from data_engine.core.config import get_data_engine_settings  # noqa: E402
from data_engine.core.registry import SOURCE_DEFINITIONS  # noqa: E402
from data_engine.monitoring.ingestion_status import load_recent_run_manifests  # noqa: E402


def _source_code_from_name(source_name: str) -> str:
    return next(
        (c for c, d in SOURCE_DEFINITIONS.items() if d.source_name == source_name),
        source_name,
    )


def list_observations(
    db: Session | None,
    *,
    source_code: str | None = None,
    dataset_code: str | None = None,
    metric: str | None = None,
    geo_code: str | None = None,
    start_period: date | None = None,
    end_period: date | None = None,
    frequency: str | None = None,
    quality_status: str | None = None,
    vintage: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ObservationsListResponse:
    health = check_database_health()
    db_connected = health.connected and health.schema_initialized

    if db_connected and db is not None:
        try:
            stmt = (
                select(Observation, DataSource, GeoUnit)
                .join(DataSource, Observation.source_id == DataSource.id)
                .join(GeoUnit, Observation.geo_id == GeoUnit.id)
            )
            if source_code and source_code in SOURCE_DEFINITIONS:
                stmt = stmt.where(
                    DataSource.name == SOURCE_DEFINITIONS[source_code].source_name
                )
            if dataset_code:
                stmt = stmt.where(Observation.dataset_code == dataset_code)
            if metric:
                stmt = stmt.where(Observation.metric == metric)
            if geo_code:
                stmt = stmt.where(GeoUnit.code == geo_code)
            if start_period:
                stmt = stmt.where(Observation.period_end >= start_period)
            if end_period:
                stmt = stmt.where(Observation.period_start <= end_period)
            if frequency:
                stmt = stmt.where(Observation.period_frequency == frequency)
            if quality_status:
                stmt = stmt.where(Observation.quality_status == quality_status)
            if vintage:
                stmt = stmt.where(Observation.vintage == vintage)

            total = int(
                db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            )
            rows = db.execute(
                stmt.order_by(Observation.period_end.desc(), Observation.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()

            items = [
                ObservationRead(
                    id=str(obs.id),
                    source_code=_source_code_from_name(src.name),
                    dataset_code=obs.dataset_code,
                    geo_code=geo.code,
                    geo_name=geo.name,
                    geo_type=geo.geo_type,
                    metric=obs.metric,
                    original_metric=obs.original_metric,
                    period_start=obs.period_start,
                    period_end=obs.period_end,
                    period_frequency=obs.period_frequency,
                    value=obs.value,
                    original_value=obs.original_value,
                    unit=obs.unit,
                    original_unit=obs.original_unit,
                    published_at=obs.published_at,
                    retrieved_at=obs.retrieved_at,
                    processed_at=obs.processed_at,
                    vintage=obs.vintage,
                    revision_status=obs.revision_status,
                    quality_status=obs.quality_status,
                    is_derived=obs.is_derived,
                    dimension_key=obs.dimension_key,
                    metadata=obs.extra_metadata or {},
                )
                for obs, src, geo in rows
            ]
            return ObservationsListResponse(
                items=items, total=total, limit=limit, offset=offset, db_connected=True
            )
        except SQLAlchemyError:
            db_connected = False

    # Local processed JSONL fallback when PostgreSQL is offline (deduped by composite key)
    processed_root = get_data_engine_settings().storage_root_path / "processed"
    records: list[ObservationRead] = []
    seen_keys: set[tuple[Any, ...]] = set()
    if processed_root.exists():
        for jsonl_file in sorted(
            processed_root.rglob("*.jsonl"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            for line in jsonl_file.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    obs = ObservationRead.model_validate(raw)
                except Exception:
                    continue
                comp_key = (
                    obs.source_code,
                    obs.dataset_code,
                    obs.geo_code,
                    obs.metric,
                    obs.period_start,
                    obs.period_end,
                    obs.vintage,
                    obs.dimension_key,
                )
                if comp_key in seen_keys:
                    continue
                seen_keys.add(comp_key)
                if source_code and obs.source_code != source_code:
                    continue
                if dataset_code and obs.dataset_code != dataset_code:
                    continue
                if metric and obs.metric != metric:
                    continue
                if geo_code and obs.geo_code != geo_code:
                    continue
                if frequency and obs.period_frequency != frequency:
                    continue
                if quality_status and obs.quality_status != quality_status:
                    continue
                if vintage and obs.vintage != vintage:
                    continue
                records.append(obs)
                if len(records) >= 500:
                    break

    total = len(records)
    sliced = records[offset : offset + limit]
    return ObservationsListResponse(
        items=sliced, total=total, limit=limit, offset=offset, db_connected=False
    )


def get_data_quality_summary(db: Session | None) -> DataQualitySummaryResponse:
    health = check_database_health()
    db_connected = health.connected and health.schema_initialized

    if db_connected and db is not None:
        try:
            accepted = int(
                db.scalar(
                    select(func.count(Observation.id)).where(
                        Observation.quality_status == "ACCEPTED"
                    )
                )
                or 0
            )
            accepted_warn = int(
                db.scalar(
                    select(func.count(Observation.id)).where(
                        Observation.quality_status == "ACCEPTED_WITH_WARNINGS"
                    )
                )
                or 0
            )
            quarantined = int(
                db.scalar(
                    select(func.coalesce(func.sum(IngestionRun.records_quarantined), 0))
                )
                or 0
            )
            rejected = int(
                db.scalar(
                    select(func.coalesce(func.sum(IngestionRun.records_rejected), 0))
                )
                or 0
            )
            dupes = int(
                db.scalar(
                    select(func.coalesce(func.sum(IngestionRun.duplicates_skipped), 0))
                )
                or 0
            )
            warnings = int(
                db.scalar(
                    select(func.coalesce(func.sum(IngestionRun.warnings_count), 0))
                )
                or 0
            )
            return DataQualitySummaryResponse(
                total_accepted=accepted + accepted_warn,
                total_accepted_with_warnings=accepted_warn,
                total_quarantined=quarantined,
                total_rejected=rejected,
                total_duplicates_skipped=dupes,
                total_warnings=warnings,
                by_source=[
                    {
                        "source_code": _source_code_from_name(src_name),
                        "accepted": int(acc or 0),
                        "quarantined": int(quar or 0),
                        "rejected": int(rej or 0),
                        "duplicates": int(dup or 0),
                        "warnings": int(warn or 0),
                    }
                    for src_name, acc, quar, rej, dup, warn in db.execute(
                        select(
                            DataSource.name,
                            func.coalesce(func.sum(IngestionRun.records_accepted), 0),
                            func.coalesce(func.sum(IngestionRun.records_quarantined), 0),
                            func.coalesce(func.sum(IngestionRun.records_rejected), 0),
                            func.coalesce(func.sum(IngestionRun.duplicates_skipped), 0),
                            func.coalesce(func.sum(IngestionRun.warnings_count), 0),
                        )
                        .join(DataSource, IngestionRun.source_id == DataSource.id)
                        .group_by(DataSource.name)
                    ).all()
                ],
                db_connected=True,
            )
        except SQLAlchemyError:
            db_connected = False

    manifests = load_recent_run_manifests(limit=50)
    latest_by_source_dataset: dict[tuple[str, str], dict[str, Any]] = {}
    for entry in manifests:
        res = entry.get("result") or {}
        key = (str(res.get("source_code", "unknown")), str(res.get("dataset_code") or "default"))
        if key not in latest_by_source_dataset:
            latest_by_source_dataset[key] = res

    by_source_map: dict[str, dict[str, Any]] = {}
    total_acc = total_quar = total_rej = total_dup = total_warn = 0

    for (code, _ds), res in latest_by_source_dataset.items():
        bucket = by_source_map.setdefault(
            code,
            {
                "source_code": code,
                "accepted": 0,
                "quarantined": 0,
                "rejected": 0,
                "duplicates": 0,
                "warnings": 0,
            },
        )
        acc = int(res.get("records_accepted", 0))
        quar = int(res.get("records_quarantined", 0))
        rej = int(res.get("records_rejected", 0))
        dup = int(res.get("duplicates_skipped", 0))
        warn = int(res.get("warnings_count", 0))

        bucket["accepted"] += acc
        bucket["quarantined"] += quar
        bucket["rejected"] += rej
        bucket["duplicates"] += dup
        bucket["warnings"] += warn

        total_acc += acc
        total_quar += quar
        total_rej += rej
        total_dup += dup
        total_warn += warn

    return DataQualitySummaryResponse(
        total_accepted=total_acc,
        total_accepted_with_warnings=total_warn,
        total_quarantined=total_quar,
        total_rejected=total_rej,
        total_duplicates_skipped=total_dup,
        total_warnings=total_warn,
        by_source=list(by_source_map.values()),
        db_connected=False,
    )


def list_data_quality_checks(
    db: Session | None,
    *,
    source_code: str | None = None,
    limit: int = 50,
) -> list[DataQualityCheckRead]:
    health = check_database_health()
    if health.connected and health.schema_initialized and db is not None:
        try:
            stmt = select(DataQualityCheck).order_by(
                DataQualityCheck.checked_at.desc()
            )
            if source_code and source_code in SOURCE_DEFINITIONS:
                src = db.scalar(
                    select(DataSource).where(
                        DataSource.name == SOURCE_DEFINITIONS[source_code].source_name
                    )
                )
                if src is None:
                    return []
                stmt = stmt.join(
                    IngestionRun, DataQualityCheck.ingestion_id == IngestionRun.id
                ).where(IngestionRun.source_id == src.id)
            rows = db.scalars(stmt.limit(limit)).all()
            return [
                DataQualityCheckRead(
                    id=str(r.id),
                    ingestion_id=str(r.ingestion_id),
                    observation_id=str(r.observation_id) if r.observation_id else None,
                    check_name=r.check_name,
                    status=r.status,
                    severity=r.severity,
                    expected_condition=r.expected_condition,
                    actual_result=r.actual_result,
                    checked_at=r.checked_at,
                )
                for r in rows
            ]
        except SQLAlchemyError:
            pass
    return []


def get_data_coverage(db: Session | None) -> DataCoverageResponse:
    obs_resp = list_observations(db, limit=500, offset=0)
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for obs in obs_resp.items:
        key = (obs.source_code, obs.dataset_code)
        entry = grouped.setdefault(
            key,
            {
                "source_code": obs.source_code,
                "dataset_code": obs.dataset_code,
                "frequency": obs.period_frequency,
                "first_available_period": obs.period_start,
                "latest_available_period": obs.period_end,
                "accepted_observations": 0,
                "geos": set(),
                "last_updated_at": obs.processed_at,
            },
        )
        entry["accepted_observations"] += 1
        entry["geos"].add(obs.geo_code)
        if obs.period_start < entry["first_available_period"]:
            entry["first_available_period"] = obs.period_start
        if obs.period_end > entry["latest_available_period"]:
            entry["latest_available_period"] = obs.period_end

    items = [
        DataCoverageItem(
            source_code=v["source_code"],
            dataset_code=v["dataset_code"],
            frequency=v["frequency"],
            first_available_period=v["first_available_period"],
            latest_available_period=v["latest_available_period"],
            accepted_observations=v["accepted_observations"],
            geographic_coverage=sorted(v["geos"]),
            last_updated_at=v["last_updated_at"],
        )
        for v in grouped.values()
    ]
    return DataCoverageResponse(items=items, db_connected=obs_resp.db_connected)
