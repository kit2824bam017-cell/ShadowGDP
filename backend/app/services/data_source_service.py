from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.session import check_database_health  # noqa: E402
from app.models.observation import Observation  # noqa: E402
from app.models.source import (  # noqa: E402
    DataSource,
    IngestionRun,
    SourceRegistry,
    SourceSnapshot,
)
from app.schemas.data_sources import (  # noqa: E402
    DataSourceDetailResponse,
    DataSourcesListResponse,
    DataSourceSummary,
    DatasetSummary,
)
from data_engine.core.config import get_data_engine_settings  # noqa: E402
from data_engine.core.registry import SOURCE_DEFINITIONS  # noqa: E402
from data_engine.ingestion.satellite.viirs.earth_engine import (  # noqa: E402
    check_earth_engine_credentials,
)
from data_engine.monitoring.ingestion_status import load_recent_run_manifests  # noqa: E402


def _source_enabled_in_config(source_code: str) -> bool:
    cfg = get_data_engine_settings()
    return {
        "nasa_viirs": cfg.viirs_enabled,
        "cea": cfg.cea_enabled,
        "mospi": cfg.mospi_enabled,
        "ports": cfg.ports_enabled,
    }.get(source_code, True)


def _compute_connection_status(
    source_code: str,
    is_enabled: bool,
    db_connected: bool,
    latest_run_status: str | None,
) -> str:
    if not is_enabled:
        return "disabled"
    if source_code == "nasa_viirs":
        ok, _ = check_earth_engine_credentials(
            get_data_engine_settings().earth_engine_project
        )
        if not ok:
            return "auth_required"
    if latest_run_status == "auth_required":
        return "auth_required"
    if not db_connected:
        return "ready_local_only"
    return "ready"


def list_data_sources(db: Session | None) -> DataSourcesListResponse:
    """List all registered sources combining DB state and local manifest telemetry."""
    health = check_database_health()
    db_connected = health.connected and health.schema_initialized
    manifests = load_recent_run_manifests(limit=50)

    summaries: list[DataSourceSummary] = []

    for code, defn in SOURCE_DEFINITIONS.items():
        enabled = _source_enabled_in_config(code)
        last_success: datetime | None = None
        latest_period: date | None = None
        accepted_count = 0
        quarantined_count = 0
        rejected_count = 0
        raw_count = 0
        latest_run_status: str | None = None
        latest_run_id: str | None = None
        warnings_count = 0

        if db_connected and db is not None:
            try:
                reg = db.scalar(
                    select(SourceRegistry).where(SourceRegistry.source_code == code)
                )
                if reg is not None:
                    enabled = reg.is_enabled
                src_row = (
                    db.get(DataSource, reg.source_id)
                    if reg and reg.source_id
                    else db.scalar(
                        select(DataSource).where(DataSource.name == defn.source_name)
                    )
                )
                if src_row is not None:
                    latest_run = db.scalar(
                        select(IngestionRun)
                        .where(IngestionRun.source_id == src_row.id)
                        .order_by(IngestionRun.started_at.desc())
                    )
                    if latest_run is not None:
                        latest_run_status = latest_run.status
                        latest_run_id = str(latest_run.id)
                        warnings_count = latest_run.warnings_count

                    last_ok = db.scalar(
                        select(IngestionRun)
                        .where(
                            IngestionRun.source_id == src_row.id,
                            IngestionRun.status.in_(("completed", "partial")),
                        )
                        .order_by(IngestionRun.completed_at.desc())
                    )
                    if last_ok is not None:
                        last_success = last_ok.completed_at

                    accepted_count = int(
                        db.scalar(
                            select(func.count(Observation.id)).where(
                                Observation.source_id == src_row.id,
                                Observation.quality_status.in_(
                                    ("ACCEPTED", "ACCEPTED_WITH_WARNINGS")
                                ),
                            )
                        )
                        or 0
                    )
                    latest_period = db.scalar(
                        select(func.max(Observation.period_end)).where(
                            Observation.source_id == src_row.id
                        )
                    )
                    raw_count = int(
                        db.scalar(
                            select(func.count(SourceSnapshot.id)).where(
                                SourceSnapshot.source_id == src_row.id
                            )
                        )
                        or 0
                    )
                    quarantined_count = int(
                        db.scalar(
                            select(
                                func.coalesce(
                                    func.sum(IngestionRun.records_quarantined), 0
                                )
                            ).where(IngestionRun.source_id == src_row.id)
                        )
                        or 0
                    )
                    rejected_count = int(
                        db.scalar(
                            select(
                                func.coalesce(
                                    func.sum(IngestionRun.records_rejected), 0
                                )
                            ).where(IngestionRun.source_id == src_row.id)
                        )
                        or 0
                    )
            except SQLAlchemyError:
                db_connected = False

        if not db_connected:
            # Summarize from latest local run manifest per dataset (avoid double-counting re-runs)
            src_manifests = [
                m["result"]
                for m in manifests
                if m.get("result", {}).get("source_code") == code
            ]
            if src_manifests:
                latest = src_manifests[0]
                latest_run_status = latest.get("status")
                latest_run_id = latest.get("ingestion_run_id")

                latest_by_dataset: dict[str, dict[str, Any]] = {}
                for run_m in src_manifests:
                    ds_key = str(run_m.get("dataset_code") or "default")
                    if ds_key not in latest_by_dataset:
                        latest_by_dataset[ds_key] = run_m

                dedup_runs = list(latest_by_dataset.values())
                warnings_count = sum(m.get("warnings_count", 0) for m in dedup_runs)
                accepted_count = sum(m.get("records_accepted", 0) for m in dedup_runs)
                quarantined_count = sum(
                    m.get("records_quarantined", 0) for m in dedup_runs
                )
                rejected_count = sum(m.get("records_rejected", 0) for m in dedup_runs)
                raw_count = sum(m.get("files_discovered", 0) for m in dedup_runs)
                ok_runs = [
                    m for m in src_manifests if m.get("status") in {"completed", "partial"}
                ]
                if ok_runs:
                    comp = ok_runs[0].get("completed_at")
                    if comp:
                        last_success = datetime.fromisoformat(comp)
                    cov_end = ok_runs[0].get("coverage_end")
                    if cov_end:
                        latest_period = date.fromisoformat(cov_end)

        quality_status = (
            "no_data"
            if accepted_count == 0 and quarantined_count == 0 and rejected_count == 0
            else "warnings"
            if quarantined_count > 0 or rejected_count > 0 or warnings_count > 0
            else "verified"
        )

        summaries.append(
            DataSourceSummary(
                source_code=defn.source_code,
                source_name=defn.source_name,
                provider=defn.provider,
                source_type=defn.source_type,
                base_url=defn.base_url,
                access_method=defn.access_method,
                expected_frequency=defn.expected_frequency,
                is_enabled=enabled,
                connection_status=_compute_connection_status(
                    code, enabled, db_connected, latest_run_status
                ),
                last_successful_ingestion=last_success,
                latest_reference_period=latest_period,
                accepted_observations=accepted_count,
                quarantined_observations=quarantined_count,
                rejected_observations=rejected_count,
                raw_file_count=raw_count,
                latest_run_status=latest_run_status,
                latest_run_id=latest_run_id,
                quality_status=quality_status,
                warnings_count=warnings_count,
                datasets=list(defn.datasets),
                description=defn.description,
                license_info=defn.license_info,
            )
        )

    return DataSourcesListResponse(
        items=summaries,
        total=len(summaries),
        db_connected=db_connected,
        message=(
            "Live PostgreSQL telemetry active."
            if db_connected
            else "PostgreSQL unavailable; reporting source registry and local ingestion manifests."
        ),
    )


def get_data_source_detail(
    source_code: str, db: Session | None
) -> DataSourceDetailResponse | None:
    if source_code not in SOURCE_DEFINITIONS:
        return None

    all_sources = list_data_sources(db)
    summary = next(
        (item for item in all_sources.items if item.source_code == source_code), None
    )
    if summary is None:
        return None

    defn = SOURCE_DEFINITIONS[source_code]
    datasets: list[DatasetSummary] = []
    recent_snapshots: list[dict[str, Any]] = []

    if all_sources.db_connected and db is not None:
        src_row = db.scalar(
            select(DataSource).where(DataSource.name == defn.source_name)
        )
        for ds in defn.datasets:
            snap_count = 0
            obs_count = 0
            min_p = None
            max_p = None
            if src_row is not None:
                snap_count = int(
                    db.scalar(
                        select(func.count(SourceSnapshot.id)).where(
                            SourceSnapshot.source_id == src_row.id,
                            SourceSnapshot.dataset_code == ds,
                        )
                    )
                    or 0
                )
                obs_count = int(
                    db.scalar(
                        select(func.count(Observation.id)).where(
                            Observation.source_id == src_row.id,
                            Observation.dataset_code == ds,
                        )
                    )
                    or 0
                )
                min_p = db.scalar(
                    select(func.min(Observation.period_start)).where(
                        Observation.source_id == src_row.id,
                        Observation.dataset_code == ds,
                    )
                )
                max_p = db.scalar(
                    select(func.max(Observation.period_end)).where(
                        Observation.source_id == src_row.id,
                        Observation.dataset_code == ds,
                    )
                )
            datasets.append(
                DatasetSummary(
                    dataset_code=ds,
                    frequency=defn.expected_frequency,
                    snapshots_count=snap_count,
                    accepted_observations=obs_count,
                    earliest_period=min_p,
                    latest_period=max_p,
                )
            )
        if src_row is not None:
            snaps = db.scalars(
                select(SourceSnapshot)
                .where(SourceSnapshot.source_id == src_row.id)
                .order_by(SourceSnapshot.retrieved_at.desc())
                .limit(10)
            ).all()
            recent_snapshots = [
                {
                    "id": str(s.id),
                    "dataset_code": s.dataset_code,
                    "filename": s.original_filename,
                    "storage_path": s.storage_path,
                    "file_size": s.file_size,
                    "checksum_sha256": s.checksum_sha256,
                    "retrieved_at": s.retrieved_at.isoformat(),
                }
                for s in snaps
            ]
    else:
        for ds in defn.datasets:
            datasets.append(
                DatasetSummary(
                    dataset_code=ds,
                    frequency=defn.expected_frequency,
                )
            )

    return DataSourceDetailResponse(
        source=summary,
        datasets=datasets,
        recent_snapshots=recent_snapshots,
    )
