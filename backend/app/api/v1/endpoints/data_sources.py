from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.data_sources import (
    DataSourceDetailResponse,
    DataSourcesListResponse,
    DataSourceSummary,
    DatasetSummary,
)
from app.services.data_source_service import (
    get_data_source_detail,
    list_data_sources,
)

router = APIRouter(prefix="/data-sources", tags=["Data Sources"])


@router.get("", response_model=DataSourcesListResponse)
def get_data_sources(db: Session = Depends(get_db)) -> DataSourcesListResponse:
    return list_data_sources(db)


@router.get("/{source_id}", response_model=DataSourceDetailResponse)
def get_data_source(
    source_id: str, db: Session = Depends(get_db)
) -> DataSourceDetailResponse:
    detail = get_data_source_detail(source_id, db)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source '{source_id}' not found.",
        )
    return detail


@router.get("/{source_id}/datasets", response_model=list[DatasetSummary])
def get_data_source_datasets(
    source_id: str, db: Session = Depends(get_db)
) -> list[DatasetSummary]:
    detail = get_data_source_detail(source_id, db)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source '{source_id}' not found.",
        )
    return detail.datasets


@router.get("/{source_id}/status", response_model=DataSourceSummary)
def get_data_source_status(
    source_id: str, db: Session = Depends(get_db)
) -> DataSourceSummary:
    detail = get_data_source_detail(source_id, db)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source '{source_id}' not found.",
        )
    return detail.source
