from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.endpoints.ingestion import _verify_trigger_access
from app.db.session import get_db
from app.schemas.geospatial import (
    GeospatialRunRead,
    GeospatialRunsResponse,
    JobEnqueuedResponse,
    TriggerBoundaryImportRequest,
    TriggerViirsProcessRequest,
)
from app.services.geospatial_service import (
    enqueue_boundary_import,
    enqueue_viirs_processing,
    get_geospatial_run_detail,
    get_viirs_coverage_and_aggregates,
    list_geospatial_runs,
)

router = APIRouter(prefix="/geospatial", tags=["Geospatial"])


@router.get("/runs", response_model=GeospatialRunsResponse)
def list_runs(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> GeospatialRunsResponse:
    return list_geospatial_runs(db, limit=limit)


@router.get("/runs/{run_id}", response_model=GeospatialRunRead)
def get_run(run_id: str, db: Session = Depends(get_db)) -> GeospatialRunRead:
    run = get_geospatial_run_detail(db, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Geospatial processing run '{run_id}' not found.",
        )
    return run


@router.post(
    "/boundaries/import",
    response_model=JobEnqueuedResponse,
    dependencies=[Depends(_verify_trigger_access)],
)
def trigger_boundary_import(
    payload: TriggerBoundaryImportRequest,
    background_tasks: BackgroundTasks,
) -> JobEnqueuedResponse:
    return enqueue_boundary_import(
        background_tasks,
        simplified=payload.simplified,
        dry_run=payload.dry_run,
    )


@router.post(
    "/viirs/process",
    response_model=JobEnqueuedResponse,
    dependencies=[Depends(_verify_trigger_access)],
)
def trigger_viirs_processing(
    payload: TriggerViirsProcessRequest,
    background_tasks: BackgroundTasks,
) -> JobEnqueuedResponse:
    return enqueue_viirs_processing(
        background_tasks,
        start_date=payload.start_date,
        end_date=payload.end_date,
        dry_run=payload.dry_run,
    )


@router.get("/viirs/coverage")
def get_viirs_coverage(db: Session = Depends(get_db)) -> dict[str, Any]:
    data = get_viirs_coverage_and_aggregates(db, limit=50)
    return {
        "source": data["source"],
        "status": data["status"],
        "reason": data["reason"],
        "total_district_observations": data["total_district_observations"],
        "valid_observations": data["valid_observations"],
        "db_connected": data["db_connected"],
    }


@router.get("/viirs/district-aggregates")
def get_viirs_district_aggregates(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_viirs_coverage_and_aggregates(db, limit=limit)
