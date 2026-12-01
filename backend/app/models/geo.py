from __future__ import annotations

import uuid
from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base


class GeoUnit(Base):
    """Geographical administrative or analytical spatial unit (country, state, district)."""

    __tablename__ = "geo_units"
    __table_args__ = (
        UniqueConstraint(
            "parent_id",
            "geo_type",
            "normalized_name",
            "boundary_vintage",
            name="uq_geo_units_parent_level_name_vintage",
        ),
        Index("ix_geo_units_geo_type", "geo_type"),
        Index("ix_geo_units_parent_id", "parent_id"),
        Index("ix_geo_units_normalized_name", "normalized_name"),
        Index("ix_geo_units_level", "level"),
        Index("ix_geo_units_state_code", "state_code"),
        Index("ix_geo_units_boundary", "boundary", postgresql_using="gist"),
        Index("ix_geo_units_centroid", "centroid", postgresql_using="gist"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    geo_type: Mapped[str] = mapped_column(String(64), nullable=False)
    level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("geo_units.id", ondelete="SET NULL"),
        nullable=True,
    )
    country_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    state_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    district_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    boundary: Mapped[object | None] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False).with_variant(
            Text(), "sqlite"
        ),
        nullable=True,
    )
    area_sq_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid: Mapped[object | None] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=False).with_variant(
            Text(), "sqlite"
        ),
        nullable=True,
    )
    boundary_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    boundary_vintage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    boundary_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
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
