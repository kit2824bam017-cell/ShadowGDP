from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.observations import (
    DataQualityCheckRead,
    DataQualitySummaryResponse,
)
from app.services.data_quality_service import (
    get_data_quality_summary,
    list_data_quality_checks,
)
from data_engine.core.registry import SOURCE_DEFINITIONS

router = APIRouter(prefix="/data-quality", tags=["Data Quality"])


@router.get("/summary", response_model=DataQualitySummaryResponse)
def get_quality_summary(db: Session = Depends(get_db)) -> DataQualitySummaryResponse:
    return get_data_quality_summary(db)


@router.get("/checks", response_model=list[DataQualityCheckRead])
def get_quality_checks(
    source_code: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[DataQualityCheckRead]:
    return list_data_quality_checks(db, source_code=source_code, limit=limit)


@router.get("/source/{source_code}", response_model=list[DataQualityCheckRead])
def get_quality_checks_for_source(
    source_code: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[DataQualityCheckRead]:
    if source_code not in SOURCE_DEFINITIONS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown data source '{source_code}'.",
        )
    return list_data_quality_checks(db, source_code=source_code, limit=limit)
