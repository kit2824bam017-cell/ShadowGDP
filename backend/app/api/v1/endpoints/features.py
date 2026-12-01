from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.geospatial import (
    FeatureDefinitionRead,
    FeatureObservationRead,
    FeatureObservationsListResponse,
    FeatureQualityCheckRead,
    FeatureQualitySummaryResponse,
)
from app.services.geospatial_service import (
    get_available_periods,
    get_feature_lineage,
    get_feature_observation_detail,
    get_feature_quality_summary,
    list_feature_definitions,
    list_feature_observations,
    list_feature_quality_checks,
)
from data_engine.features.feature_registry import FEATURE_REGISTRY

router = APIRouter(prefix="/features", tags=["Features"])


@router.get("", response_model=list[FeatureDefinitionRead])
def list_features() -> list[FeatureDefinitionRead]:
    return list_feature_definitions()


@router.get("/observations", response_model=FeatureObservationsListResponse)
def get_feature_observations(
    feature_code: str | None = Query(default=None),
    geo_code: str | None = Query(default=None),
    geo_type: str | None = Query(default=None),
    frequency: str | None = Query(default=None),
    quality_status: str | None = Query(default=None),
    start_period: date | None = Query(default=None),
    end_period: date | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> FeatureObservationsListResponse:
    return list_feature_observations(
        db,
        feature_code=feature_code,
        geo_code=geo_code,
        geo_type=geo_type,
        frequency=frequency,
        quality_status=quality_status,
        start_period=start_period,
        end_period=end_period,
        limit=limit,
        offset=offset,
    )


@router.get("/observations/{observation_id}", response_model=FeatureObservationRead)
def get_feature_observation(
    observation_id: str,
    db: Session = Depends(get_db),
) -> FeatureObservationRead:
    obs = get_feature_observation_detail(db, observation_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature observation '{observation_id}' not found.",
        )
    return obs


@router.get("/available-periods")
def feature_available_periods(
    feature_code: str | None = Query(default=None),
    geo_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_available_periods(
        db, feature_code=feature_code, geo_code=geo_code
    )


@router.get("/coverage", response_model=FeatureQualitySummaryResponse)
def feature_coverage(
    db: Session = Depends(get_db),
) -> FeatureQualitySummaryResponse:
    return get_feature_quality_summary(db)


@router.get("/lineage/{observation_id}")
def feature_lineage(
    observation_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    lineage = get_feature_lineage(db, observation_id)
    if lineage is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lineage for feature observation '{observation_id}' not found.",
        )
    return lineage


@router.get("/quality/summary", response_model=FeatureQualitySummaryResponse)
def feature_quality_summary(
    db: Session = Depends(get_db),
) -> FeatureQualitySummaryResponse:
    return get_feature_quality_summary(db)


@router.get("/quality/checks", response_model=list[FeatureQualityCheckRead])
def feature_quality_checks(
    geo_code: str | None = Query(default=None),
    feature_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[FeatureQualityCheckRead]:
    return list_feature_quality_checks(
        db, geo_code=geo_code, feature_code=feature_code
    )


@router.get("/quality/geography/{geo_unit_id}", response_model=list[FeatureQualityCheckRead])
def feature_quality_by_geography(
    geo_unit_id: str,
    db: Session = Depends(get_db),
) -> list[FeatureQualityCheckRead]:
    return list_feature_quality_checks(db, geo_code=geo_unit_id)


@router.get("/quality/feature/{feature_code}", response_model=list[FeatureQualityCheckRead])
def feature_quality_by_feature(
    feature_code: str,
    db: Session = Depends(get_db),
) -> list[FeatureQualityCheckRead]:
    if feature_code not in FEATURE_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown feature '{feature_code}'.",
        )
    return list_feature_quality_checks(db, feature_code=feature_code)


@router.get("/{feature_code}", response_model=FeatureDefinitionRead)
def get_feature(feature_code: str) -> FeatureDefinitionRead:
    for item in list_feature_definitions():
        if item.feature_code == feature_code:
            return item
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Feature definition '{feature_code}' not found.",
    )
