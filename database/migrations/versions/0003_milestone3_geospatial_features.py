"""Extend schema for Milestone 3 geospatial boundaries, processing runs, features, lineage, and quality checks.

Revision ID: 0003_milestone3_geospatial
Revises: 0002_milestone2_ingestion
Create Date: 2026-12-01
"""
from __future__ import annotations

from typing import Sequence, Union

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_milestone3_geospatial"
down_revision: Union[str, Sequence[str], None] = "0002_milestone2_ingestion"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend geo_units with hierarchy, projected area, centroid, and boundary provenance
    op.add_column("geo_units", sa.Column("normalized_name", sa.String(length=255), nullable=True))
    op.add_column("geo_units", sa.Column("level", sa.String(length=32), nullable=True))
    op.add_column("geo_units", sa.Column("country_code", sa.String(length=16), nullable=True))
    op.add_column("geo_units", sa.Column("state_code", sa.String(length=32), nullable=True))
    op.add_column("geo_units", sa.Column("district_code", sa.String(length=64), nullable=True))
    op.add_column("geo_units", sa.Column("area_sq_km", sa.Float(), nullable=True))
    op.add_column(
        "geo_units",
        sa.Column(
            "centroid",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                spatial_index=False,
            ),
            nullable=True,
        ),
    )
    op.add_column("geo_units", sa.Column("boundary_source", sa.String(length=255), nullable=True))
    op.add_column("geo_units", sa.Column("boundary_vintage", sa.String(length=64), nullable=True))
    op.add_column("geo_units", sa.Column("boundary_version", sa.String(length=64), nullable=True))
    op.add_column(
        "geo_units",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_index("ix_geo_units_normalized_name", "geo_units", ["normalized_name"])
    op.create_index("ix_geo_units_level", "geo_units", ["level"])
    op.create_index("ix_geo_units_state_code", "geo_units", ["state_code"])
    op.create_index("ix_geo_units_centroid", "geo_units", ["centroid"], postgresql_using="gist")
    op.create_unique_constraint(
        "uq_geo_units_parent_level_name_vintage",
        "geo_units",
        ["parent_id", "geo_type", "normalized_name", "boundary_vintage"],
    )

    # 2. boundary_datasets
    op.create_table(
        "boundary_datasets",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("dataset_name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("vintage", sa.String(length=64), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license", sa.Text(), nullable=True),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dataset_name", "version", "checksum", name="uq_boundary_dataset_ver"),
    )

    # 3. geospatial_processing_runs
    op.create_table(
        "geospatial_processing_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("processing_type", sa.String(length=64), nullable=False),
        sa.Column("source_dataset", sa.String(length=128), nullable=False),
        sa.Column("boundary_version", sa.String(length=64), nullable=True),
        sa.Column("start_period", sa.Date(), nullable=True),
        sa.Column("end_period", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "configuration",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_geospatial_runs_type_started",
        "geospatial_processing_runs",
        ["processing_type", sa.text("started_at DESC")],
    )

    # 4. feature_definitions
    op.create_table(
        "feature_definitions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("feature_code", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_dataset", sa.String(length=128), nullable=False),
        sa.Column("source_indicator", sa.String(length=128), nullable=True),
        sa.Column("unit", sa.String(length=64), nullable=False),
        sa.Column("spatial_resolution", sa.String(length=64), nullable=False),
        sa.Column("temporal_resolution", sa.String(length=64), nullable=False),
        sa.Column("aggregation_method", sa.String(length=128), nullable=False),
        sa.Column("transformation", sa.String(length=128), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column(
            "configuration",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("feature_code", "version", name="uq_feature_def_code_ver"),
    )
    op.create_index("ix_feature_definitions_code", "feature_definitions", ["feature_code"])

    # 5. feature_observations
    op.create_table(
        "feature_observations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("feature_definition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("geo_unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("original_frequency", sa.String(length=32), nullable=False),
        sa.Column("aligned_period", sa.String(length=32), nullable=False),
        sa.Column("alignment_method", sa.String(length=64), nullable=False),
        sa.Column("alignment_version", sa.String(length=32), nullable=False),
        sa.Column("availability_status", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(length=64), nullable=False),
        sa.Column("quality_status", sa.String(length=32), nullable=False),
        sa.Column("coverage_percentage", sa.Float(), nullable=True),
        sa.Column("processing_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("feature_version", sa.String(length=32), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["feature_definition_id"], ["feature_definitions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["geo_unit_id"], ["geo_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["processing_run_id"], ["geospatial_processing_runs.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "feature_definition_id",
            "geo_unit_id",
            "period_start",
            "period_end",
            "feature_version",
            name="uq_feature_obs_version",
        ),
    )
    op.create_index(
        "ix_feature_obs_geo_period",
        "feature_observations",
        ["geo_unit_id", "period_start", "period_end"],
    )
    op.create_index(
        "ix_feature_obs_def_period",
        "feature_observations",
        ["feature_definition_id", "period_start"],
    )
    op.create_index(
        "ix_feature_obs_quality_status",
        "feature_observations",
        ["quality_status"],
    )

    # 6. feature_lineage
    op.create_table(
        "feature_lineage",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("feature_observation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_observation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("transformation", sa.String(length=128), nullable=False),
        sa.Column("transformation_version", sa.String(length=32), nullable=False),
        sa.Column("input_quality_status", sa.String(length=32), nullable=True),
        sa.Column("output_quality_status", sa.String(length=32), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["feature_observation_id"], ["feature_observations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["source_observation_id"], ["observations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["source_snapshot_id"], ["source_snapshots.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_feature_lineage_feature_obs",
        "feature_lineage",
        ["feature_observation_id"],
    )

    # 7. feature_quality_checks
    op.create_table(
        "feature_quality_checks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("feature_observation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("geospatial_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("geo_unit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("check_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("actual_value", sa.Text(), nullable=True),
        sa.Column("expected_value", sa.Text(), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["feature_observation_id"], ["feature_observations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["geo_unit_id"], ["geo_units.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["geospatial_run_id"], ["geospatial_processing_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_feature_quality_status", "feature_quality_checks", ["status"]
    )
    op.create_index(
        "ix_feature_quality_geo", "feature_quality_checks", ["geo_unit_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_feature_quality_geo", table_name="feature_quality_checks")
    op.drop_index("ix_feature_quality_status", table_name="feature_quality_checks")
    op.drop_table("feature_quality_checks")

    op.drop_index("ix_feature_lineage_feature_obs", table_name="feature_lineage")
    op.drop_table("feature_lineage")

    op.drop_index("ix_feature_obs_quality_status", table_name="feature_observations")
    op.drop_index("ix_feature_obs_def_period", table_name="feature_observations")
    op.drop_index("ix_feature_obs_geo_period", table_name="feature_observations")
    op.drop_table("feature_observations")

    op.drop_index("ix_feature_definitions_code", table_name="feature_definitions")
    op.drop_table("feature_definitions")

    op.drop_index("ix_geospatial_runs_type_started", table_name="geospatial_processing_runs")
    op.drop_table("geospatial_processing_runs")

    op.drop_table("boundary_datasets")

    op.drop_constraint(
        "uq_geo_units_parent_level_name_vintage", "geo_units", type_="unique"
    )
    op.drop_index("ix_geo_units_centroid", table_name="geo_units")
    op.drop_index("ix_geo_units_state_code", table_name="geo_units")
    op.drop_index("ix_geo_units_level", table_name="geo_units")
    op.drop_index("ix_geo_units_normalized_name", table_name="geo_units")
    for col_name in (
        "updated_at",
        "boundary_version",
        "boundary_vintage",
        "boundary_source",
        "centroid",
        "area_sq_km",
        "district_code",
        "state_code",
        "country_code",
        "level",
        "normalized_name",
    ):
        op.drop_column("geo_units", col_name)
