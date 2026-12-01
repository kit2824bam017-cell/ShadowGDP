from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GeoUnitRead(BaseModel):
    """Public representation of a geographical unit (without raw geometry blob)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    geo_type: str
    parent_id: uuid.UUID | None = None
    created_at: datetime


class RegionsResponse(BaseModel):
    """Response schema for `/api/v1/regions`."""

    items: list[GeoUnitRead]
    total: int
    seeded: bool
    message: str
