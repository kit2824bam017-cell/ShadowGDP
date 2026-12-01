from __future__ import annotations

import uuid
from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base


class GeoUnit(Base):
    """Geographical administrative or analytical spatial unit (country, state, district)."""

    __tablename__ = "geo_units"
    __table_args__ = (
        Index("ix_geo_units_geo_type", "geo_type"),
        Index("ix_geo_units_parent_id", "parent_id"),
        Index("ix_geo_units_boundary", "boundary", postgresql_using="gist"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    geo_type: Mapped[str] = mapped_column(String(64), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("geo_units.id", ondelete="SET NULL"),
        nullable=True,
    )
    boundary: Mapped[object | None] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False).with_variant(
            Text(), "sqlite"
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )

    parent: Mapped[GeoUnit | None] = relationship(
        "GeoUnit",
        remote_side=[id],
        back_populates="children",
    )
    children: Mapped[list[GeoUnit]] = relationship(
        "GeoUnit",
        back_populates="parent",
    )
