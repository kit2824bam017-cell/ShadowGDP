from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.observations import (
    DataCoverageResponse,
    ObservationRead,
    ObservationsListResponse,
)
from app.services.data_quality_service import (
    get_data_coverage,
    list_observations,
)

router = APIRouter(tags=["Observations & Coverage"])


@router.get("/observations", response_model=ObservationsListResponse)
def get_observations(
    source: str | None = Query(default=None),
    dataset: str | None = Query(default=None),
    metric: str | None = Query(default=None),
    geo_code: str | None = Query(default=None),
    start_period: date | None = Query(default=None),
    end_period: date | None = Query(default=None),
    frequency: str | None = Query(default=None),
    quality_status: str | None = Query(default=None),
    vintage: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ObservationsListResponse:
    return list_observations(
        db,
        source_code=source,
        dataset_code=dataset,
        metric=metric,
        geo_code=geo_code,
        start_period=start_period,
        end_period=end_period,
        frequency=frequency,
        quality_status=quality_status,
        vintage=vintage,
        limit=limit,
        offset=offset,
    )


@router.get("/observations/{observation_id}", response_model=ObservationRead)
def get_observation_by_id(
    observation_id: str,
    db: Session = Depends(get_db),
) -> ObservationRead:
    resp = list_observations(db, limit=500, offset=0)
    match = next((o for o in resp.items if o.id == observation_id), None)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Observation '{observation_id}' not found.",
        )
    return match


@router.get("/data-coverage", response_model=DataCoverageResponse)
def get_coverage(db: Session = Depends(get_db)) -> DataCoverageResponse:
    return get_data_coverage(db)
