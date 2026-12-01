from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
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
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class BoundaryDataset(Base):
    """Provenance record for an imported administrative boundary dataset."""

    __tablename__ = "boundary_datasets"
    __table_args__ = (
        UniqueConstraint("dataset_name", "version", "checksum", name="uq_boundary_dataset_ver"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    vintage: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license: Mapped[str | None] = mapped_column(Text, nullable=True)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON_VARIANT,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )


class GeospatialProcessingRun(Base):
    """Execution audit record for boundary imports, VIIRS reductions, or feature builds."""

    __tablename__ = "geospatial_processing_runs"
    __table_args__ = (
        Index("ix_geospatial_runs_type_started", "processing_type", text("started_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    processing_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(128), nullable=False)
    boundary_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    start_period: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_period: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(
        JSON_VARIANT,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSON_VARIANT,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class FeatureDefinition(Base):
    """Versioned definition of an engineered economic or geospatial feature."""

    __tablename__ = "feature_definitions"
    __table_args__ = (
        UniqueConstraint("feature_code", "version", name="uq_feature_def_code_ver"),
        Index("ix_feature_definitions_code", "feature_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    feature_code: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(128), nullable=False)
    source_indicator: Mapped[str | None] = mapped_column(String(128), nullable=True)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    spatial_resolution: Mapped[str] = mapped_column(String(64), nullable=False)
    temporal_resolution: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregation_method: Mapped[str] = mapped_column(String(128), nullable=False)
    transformation: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(
        JSON_VARIANT,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )


class FeatureObservation(Base):
    """Engineered, aligned, versioned feature value for a geography and period."""

    __tablename__ = "feature_observations"
    __table_args__ = (
        UniqueConstraint(
            "feature_definition_id",
            "geo_unit_id",
            "period_start",
            "period_end",
            "feature_version",
            name="uq_feature_obs_version",
        ),
        Index(
            "ix_feature_obs_geo_period",
            "geo_unit_id",
            "period_start",
            "period_end",
        ),
        Index(
            "ix_feature_obs_def_period",
            "feature_definition_id",
            "period_start",
        ),
        Index("ix_feature_obs_quality_status", "quality_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    feature_definition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("feature_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    geo_unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("geo_units.id", ondelete="CASCADE"),
        nullable=False,
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    original_frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    aligned_period: Mapped[str] = mapped_column(String(32), nullable=False)
    alignment_method: Mapped[str] = mapped_column(String(64), nullable=False)
    alignment_version: Mapped[str] = mapped_column(String(32), nullable=False)
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    quality_status: Mapped[str] = mapped_column(String(32), nullable=False)
    coverage_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("geospatial_processing_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    feature_version: Mapped[str] = mapped_column(String(32), nullable=False)
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON_VARIANT,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )


class FeatureLineage(Base):
    """Links each engineered feature observation back to source observations & snapshots."""

    __tablename__ = "feature_lineage"
    __table_args__ = (
        Index("ix_feature_lineage_feature_obs", "feature_observation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    feature_observation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("feature_observations.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_observation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("observations.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_snapshots.id", ondelete="SET NULL"),
        nullable=True,
    )
    transformation: Mapped[str] = mapped_column(String(128), nullable=False)
    transformation_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_quality_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    output_quality_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON_VARIANT,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )


class FeatureQualityCheck(Base):
    """Geospatial or feature-level quality check result."""

    __tablename__ = "feature_quality_checks"
    __table_args__ = (
        Index("ix_feature_quality_status", "status"),
        Index("ix_feature_quality_geo", "geo_unit_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    feature_observation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("feature_observations.id", ondelete="CASCADE"),
        nullable=True,
    )
    geospatial_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("geospatial_processing_runs.id", ondelete="CASCADE"),
        nullable=True,
    )
    geo_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("geo_units.id", ondelete="SET NULL"),
        nullable=True,
    )
    check_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    actual_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("now()"),
    )
