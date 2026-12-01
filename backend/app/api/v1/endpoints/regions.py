from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.geo import GeoUnit
from app.schemas.regions import GeoUnitRead, RegionsResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Regions"])


@router.get(
    "/regions",
    response_model=RegionsResponse,
    summary="List registered geographical units",
)
def list_regions(
    geo_type: str | None = Query(
        default=None,
        description="Optional filter such as country, state, or district.",
    ),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> RegionsResponse:
    """Return geographical units stored in PostGIS.

    In Milestone 1, returns an empty collection with an explicit message until
    Tamil Nadu and Indian administrative boundaries are seeded in Milestone 3.
    """
    try:
        stmt = select(GeoUnit).order_by(GeoUnit.name.asc()).limit(limit)
        if geo_type:
            stmt = stmt.where(GeoUnit.geo_type == geo_type)
        rows = db.scalars(stmt).all()
    except SQLAlchemyError as exc:
        logger.warning("Failed to query geo_units: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Database is unavailable or geographical schema has not been migrated yet."
            ),
        ) from exc

    items = [GeoUnitRead.model_validate(row) for row in rows]
    seeded = len(items) > 0
    message = (
        f"Loaded {len(items)} geographical unit(s)."
        if seeded
        else "Geographical seed data has not been installed yet."
    )
    return RegionsResponse(
        items=items,
        total=len(items),
        seeded=seeded,
        message=message,
    )
