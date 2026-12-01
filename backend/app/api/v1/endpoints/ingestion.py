from __future__ import annotations

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.ingestion import (
    IngestionJobAcceptedResponse,
    IngestionRunRead,
    IngestionRunsResponse,
    TriggerBackfillRequest,
    TriggerIngestionRequest,
)
from app.services.ingestion_service import (
    enqueue_ingestion_job,
    get_ingestion_run_detail,
    list_ingestion_runs,
)
from data_engine.core.contracts import ExecutionMode
from data_engine.core.registry import SOURCE_DEFINITIONS

router = APIRouter(prefix="/ingestion", tags=["Ingestion"])


def _verify_trigger_access(
    x_ingestion_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if settings.ingestion_api_key:
        if x_ingestion_key != settings.ingestion_api_key:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Valid X-Ingestion-Key header is required to trigger ingestion jobs.",
            )
    elif settings.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ingestion control endpoints are disabled in production without INGESTION_API_KEY.",
        )


@router.get("/runs", response_model=IngestionRunsResponse)
def get_runs(
    source_code: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> IngestionRunsResponse:
    return list_ingestion_runs(db, source_code=source_code, limit=limit)


@router.get("/runs/{run_id}", response_model=IngestionRunRead)
def get_run(run_id: str, db: Session = Depends(get_db)) -> IngestionRunRead:
    run = get_ingestion_run_detail(db, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingestion run '{run_id}' not found.",
        )
    return run


@router.post(
    "/{source_code}/run",
    response_model=IngestionJobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_manual_run(
    source_code: str,
    background_tasks: BackgroundTasks,
    payload: TriggerIngestionRequest = TriggerIngestionRequest(),
    _: None = Depends(_verify_trigger_access),
) -> IngestionJobAcceptedResponse:
    if source_code not in SOURCE_DEFINITIONS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown data source '{source_code}'.",
        )
    return enqueue_ingestion_job(
        background_tasks,
        source_code=source_code,
        mode=ExecutionMode.MANUAL,
        dataset_code=payload.dataset_code,
        start_date=payload.start_date,
        end_date=payload.end_date,
        limit=payload.limit,
    )


@router.post(
    "/{source_code}/backfill",
    response_model=IngestionJobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_backfill_run(
    source_code: str,
    payload: TriggerBackfillRequest,
    background_tasks: BackgroundTasks,
    _: None = Depends(_verify_trigger_access),
) -> IngestionJobAcceptedResponse:
    if source_code not in SOURCE_DEFINITIONS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown data source '{source_code}'.",
        )
    if not payload.confirm_backfill:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Historical backfill requires confirm_backfill=true.",
        )
    if payload.start_date > payload.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be <= end_date.",
        )
    return enqueue_ingestion_job(
        background_tasks,
        source_code=source_code,
        mode=ExecutionMode.HISTORICAL_BACKFILL,
        dataset_code=payload.dataset_code,
        start_date=payload.start_date,
        end_date=payload.end_date,
        limit=payload.limit_per_chunk,
    )


@router.post(
    "/runs/{run_id}/retry",
    response_model=IngestionJobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_ingestion_run(
    run_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_trigger_access),
) -> IngestionJobAcceptedResponse:
    run = get_ingestion_run_detail(db, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingestion run '{run_id}' not found.",
        )
    return enqueue_ingestion_job(
        background_tasks,
        source_code=run.source_code,
        mode=ExecutionMode.RETRY,
        dataset_code=run.dataset_code,
        limit=1,
    )


@router.post("/runs/{run_id}/cancel", response_model=IngestionJobAcceptedResponse)
def cancel_ingestion_run(
    run_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_trigger_access),
) -> IngestionJobAcceptedResponse:
    run = get_ingestion_run_detail(db, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingestion run '{run_id}' not found.",
        )
    return IngestionJobAcceptedResponse(
        job_id=run.id,
        source_code=run.source_code,
        trigger_type=run.trigger_type,
        status="cancel_requested" if run.status == "running" else run.status,
        message=(
            "Cancellation noted for running job."
            if run.status == "running"
            else f"Run already finished with status '{run.status}'."
        ),
    )
