from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.geospatial import (
    BoundaryCollectionResponse,
    GeoHierarchyItem,
    GeographyCoverageResponse,
    GeographyListResponse,
)
from app.services.geospatial_service import (
    get_boundaries_geojson,
    get_district_detail,
    get_geography_coverage,
    list_geography_units,
)

router = APIRouter(prefix="/geography", tags=["Geography"])


@router.get("/countries", response_model=GeographyListResponse)
def list_countries(db: Session = Depends(get_db)) -> GeographyListResponse:
    return list_geography_units(db, level="country")


@router.get("/states", response_model=GeographyListResponse)
def list_states(
    country_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> GeographyListResponse:
    del country_code
    return list_geography_units(db, level="state")


@router.get("/districts", response_model=GeographyListResponse)
def list_districts(
    state_code: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> GeographyListResponse:
    return list_geography_units(
        db, level="district", state_code=state_code, search=search
    )


@router.get("/districts/{district_id}", response_model=GeoHierarchyItem)
def get_district(
    district_id: str, db: Session = Depends(get_db)
) -> GeoHierarchyItem:
    item = get_district_detail(db, district_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"District '{district_id}' not found.",
        )
    return item


@router.get("/boundaries", response_model=BoundaryCollectionResponse)
def get_boundaries(
    level: str | None = Query(default=None),
    state_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> BoundaryCollectionResponse:
    return get_boundaries_geojson(db, level=level, state_code=state_code)


@router.get("/coverage", response_model=GeographyCoverageResponse)
def geography_coverage(
    db: Session = Depends(get_db),
) -> GeographyCoverageResponse:
    return get_geography_coverage(db)
