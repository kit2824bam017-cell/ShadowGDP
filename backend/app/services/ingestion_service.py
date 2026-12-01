from __future__ import annotations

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
from app.models.source import DataSource, IngestionRun  # noqa: E402
from app.schemas.ingestion import (  # noqa: E402
    IngestionJobAcceptedResponse,
    IngestionRunRead,
    IngestionRunsResponse,
)
from data_engine.core.contracts import ExecutionMode  # noqa: E402
from data_engine.core.registry import SOURCE_DEFINITIONS  # noqa: E402
from data_engine.monitoring.ingestion_status import load_recent_run_manifests  # noqa: E402
from data_engine.pipelines.historical_backfill import run_historical_backfill  # noqa: E402
from data_engine.pipelines.runner import execute_connector  # noqa: E402

_ACTIVE_JOBS: dict[str, dict[str, Any]] = {}


def _run_background_ingestion(
    job_id: str,
    source_code: str,
    mode: ExecutionMode,
    dataset_code: str | None,
    start_date: date | None,
    end_date: date | None,
    limit: int,
) -> None:
    health = check_database_health()
    db: Session | None = None
    if health.connected and health.schema_initialized:
        db = get_session_factory()()
    try:
        if mode == ExecutionMode.HISTORICAL_BACKFILL and start_date and end_date:
            results = run_historical_backfill(
                source_code,
                start_date=start_date,
                end_date=end_date,
                dataset_code=dataset_code,
                limit_per_chunk=limit,
                db=db,
            )
            _ACTIVE_JOBS[job_id] = {
                "status": results[-1].status if results else "completed",
                "chunks": len(results),
            }
        else:
            res = execute_connector(
                source_code,
                mode=mode,
                start_date=start_date,
                end_date=end_date,
                dataset_code=dataset_code,
                limit=limit,
                db=db,
            )
            _ACTIVE_JOBS[job_id] = {
                "status": res.status,
                "ingestion_run_id": str(res.ingestion_run_id),
            }
    except Exception as exc:
        _ACTIVE_JOBS[job_id] = {"status": "failed", "error": str(exc)}
    finally:
        if db is not None:
            db.close()


def enqueue_ingestion_job(
    background_tasks: BackgroundTasks,
    *,
    source_code: str,
    mode: ExecutionMode,
    dataset_code: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 1,
) -> IngestionJobAcceptedResponse:
    job_id = str(uuid.uuid4())
    _ACTIVE_JOBS[job_id] = {
        "status": "queued",
        "source_code": source_code,
        "trigger_type": mode.value,
        "queued_at": datetime.now(timezone.utc).isoformat(),
    }
    background_tasks.add_task(
        _run_background_ingestion,
        job_id,
        source_code,
        mode,
        dataset_code,
        start_date,
        end_date,
        limit,
    )
    return IngestionJobAcceptedResponse(
        job_id=job_id,
        source_code=source_code,
        trigger_type=mode.value,
        status="queued",
        message=f"Enqueued {mode.value} job for source '{source_code}'.",
    )


def list_ingestion_runs(
    db: Session | None,
    *,
    source_code: str | None = None,
    limit: int = 50,
) -> IngestionRunsResponse:
    health = check_database_health()
    db_connected = health.connected and health.schema_initialized

    if db_connected and db is not None:
        try:
            stmt = select(IngestionRun, DataSource).join(
                DataSource, IngestionRun.source_id == DataSource.id
            )
            if source_code and source_code in SOURCE_DEFINITIONS:
                stmt = stmt.where(
                    DataSource.name == SOURCE_DEFINITIONS[source_code].source_name
                )
            rows = db.execute(
                stmt.order_by(IngestionRun.started_at.desc()).limit(limit)
            ).all()

            items: list[IngestionRunRead] = []
            for run, src in rows:
                resolved_code = next(
                    (
                        c
                        for c, d in SOURCE_DEFINITIONS.items()
                        if d.source_name == src.name
                    ),
                    src.name,
                )
                duration = (run.execution_metadata or {}).get("duration_seconds")
                items.append(
                    IngestionRunRead(
                        id=str(run.id),
                        source_code=resolved_code,
                        source_name=src.name,
                        dataset_code=run.dataset_code,
                        trigger_type=run.trigger_type,
                        status=run.status,
                        started_at=run.started_at,
                        completed_at=run.completed_at,
                        records_discovered=run.records_discovered,
                        records_downloaded=run.records_downloaded,
                        records_extracted=run.records_extracted,
                        records_accepted=run.records_accepted,
                        records_rejected=run.records_rejected,
                        records_quarantined=run.records_quarantined,
                        duplicates_skipped=run.duplicates_skipped,
                        warnings_count=run.warnings_count,
                        duration_seconds=duration,
                        error_message=run.error_message,
                        execution_metadata=run.execution_metadata or {},
                    )
                )
            return IngestionRunsResponse(items=items, total=len(items), db_connected=True)
        except SQLAlchemyError:
            db_connected = False

    # Local manifest fallback when PostgreSQL is offline
    manifests = load_recent_run_manifests(limit=limit)
    items = []
    for entry in manifests:
        res = entry.get("result") or {}
        code = res.get("source_code", "unknown")
        if source_code and code != source_code:
            continue
        defn = SOURCE_DEFINITIONS.get(code)
        items.append(
            IngestionRunRead(
                id=str(res.get("ingestion_run_id")),
                source_code=code,
                source_name=defn.source_name if defn else code,
                dataset_code=res.get("dataset_code"),
                trigger_type=res.get("execution_mode", "manual"),
                status=res.get("status", "unknown"),
                started_at=datetime.fromisoformat(res["started_at"]),
                completed_at=datetime.fromisoformat(res["completed_at"])
                if res.get("completed_at")
                else None,
                records_discovered=res.get("files_discovered", 0),
                records_downloaded=res.get("files_downloaded", 0),
                records_extracted=res.get("records_extracted", 0),
                records_accepted=res.get("records_accepted", 0),
                records_rejected=res.get("records_rejected", 0),
                records_quarantined=res.get("records_quarantined", 0),
                duplicates_skipped=res.get("duplicates_skipped", 0),
                warnings_count=res.get("warnings_count", 0),
                duration_seconds=res.get("duration_seconds"),
                error_message="; ".join(res.get("errors") or []) or None,
                execution_metadata={"local_manifest": True},
            )
        )
    return IngestionRunsResponse(items=items, total=len(items), db_connected=False)


def get_ingestion_run_detail(
    db: Session | None, run_id: str
) -> IngestionRunRead | None:
    runs = list_ingestion_runs(db, limit=100)
    return next((r for r in runs.items if r.id == run_id), None)
