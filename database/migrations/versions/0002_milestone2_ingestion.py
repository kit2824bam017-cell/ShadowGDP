"""Extend schema for Milestone 2 ingestion snapshots, quality checks, errors, and unified observations.

Revision ID: 0002_milestone2_ingestion
Revises: 0001_initial_schema
Create Date: 2026-12-01
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_milestone2_ingestion"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. source_registry
    op.create_table(
        "source_registry",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_code", sa.String(length=64), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("provider", sa.String(length=255), nullable=False),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=True),
        sa.Column("access_method", sa.String(length=64), nullable=False),
        sa.Column("expected_frequency", sa.String(length=64), nullable=False),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "configuration",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_code"),
    )
    op.create_index("ix_source_registry_code", "source_registry", ["source_code"])

    # 2. source_snapshots
    op.create_table(
        "source_snapshots",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingestion_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dataset_code", sa.String(length=128), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(length=512), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=True),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("reference_period_start", sa.Date(), nullable=True),
        sa.Column("reference_period_end", sa.Date(), nullable=True),
        sa.Column(
            "retrieved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "vintage",
            sa.String(length=64),
            server_default=sa.text("'initial'"),
            nullable=False,
        ),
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
            ["ingestion_id"], ["ingestion_runs.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id",
            "dataset_code",
            "checksum_sha256",
            name="uq_source_snapshots_dedup",
        ),
    )
    op.create_index("ix_source_snapshots_checksum", "source_snapshots", ["checksum_sha256"])
    op.create_index(
        "ix_source_snapshots_source_dataset",
        "source_snapshots",
        ["source_id", "dataset_code"],
    )

    # 3. Extend ingestion_runs
    op.add_column(
        "ingestion_runs",
        sa.Column("dataset_code", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "ingestion_runs",
        sa.Column(
            "trigger_type",
            sa.String(length=32),
            server_default=sa.text("'manual'"),
            nullable=False,
        ),
    )
    for col_name in (
        "records_discovered",
        "records_downloaded",
        "records_extracted",
        "records_accepted",
        "records_rejected",
        "records_quarantined",
        "duplicates_skipped",
        "warnings_count",
    ):
        op.add_column(
            "ingestion_runs",
            sa.Column(
                col_name,
                sa.Integer(),
                server_default=sa.text("0"),
                nullable=False,
            ),
        )
    op.add_column(
        "ingestion_runs",
        sa.Column(
            "processing_version",
            sa.String(length=64),
            server_default=sa.text("'0.2.0'"),
            nullable=False,
        ),
    )
    op.add_column(
        "ingestion_runs",
        sa.Column(
            "execution_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )

    # 4. Extend observations & refine uniqueness constraint
    op.add_column(
        "observations",
        sa.Column(
            "dataset_code",
            sa.String(length=128),
            server_default=sa.text("'default'"),
            nullable=False,
        ),
    )
    op.add_column(
        "observations",
        sa.Column("original_metric", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column(
            "period_frequency",
            sa.String(length=32),
            server_default=sa.text("'unknown'"),
            nullable=False,
        ),
    )
    op.add_column(
        "observations",
        sa.Column("original_value", sa.Float(), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column("original_unit", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column(
            "revision_status",
            sa.String(length=32),
            server_default=sa.text("'initial'"),
            nullable=False,
        ),
    )
    op.add_column(
        "observations",
        sa.Column("quality_score", sa.Float(), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column("source_reference", sa.Text(), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column("raw_asset_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "observations",
        sa.Column(
            "processing_version",
            sa.String(length=64),
            server_default=sa.text("'0.2.0'"),
            nullable=False,
        ),
    )
    op.add_column(
        "observations",
        sa.Column(
            "is_derived",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "observations",
        sa.Column(
            "dimension_key",
            sa.String(length=255),
            server_default=sa.text("'default'"),
            nullable=False,
        ),
    )
    op.create_foreign_key(
        "fk_observations_raw_asset_id",
        "observations",
        "source_snapshots",
        ["raw_asset_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_constraint("uq_observations_natural", "observations", type_="unique")
    op.create_unique_constraint(
        "uq_observations_composite",
        "observations",
        [
            "geo_id",
            "source_id",
            "dataset_code",
            "metric",
            "period_start",
            "period_end",
            "vintage",
            "dimension_key",
        ],
    )
    op.create_index("ix_observations_dataset_code", "observations", ["dataset_code"])
    op.create_index("ix_observations_quality_status", "observations", ["quality_status"])

    # 5. ingestion_errors
    op.create_table(
        "ingestion_errors",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("ingestion_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("error_type", sa.String(length=128), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("record_reference", sa.String(length=255), nullable=True),
        sa.Column(
            "details",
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
            ["ingestion_id"], ["ingestion_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["source_snapshot_id"], ["source_snapshots.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ingestion_errors_ingestion_id", "ingestion_errors", ["ingestion_id"]
    )

    # 6. data_quality_checks
    op.create_table(
        "data_quality_checks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("ingestion_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("observation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("check_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("expected_condition", sa.Text(), nullable=True),
        sa.Column("actual_result", sa.Text(), nullable=True),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_id"], ["ingestion_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"], ["observations.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_data_quality_checks_ingestion_id",
        "data_quality_checks",
        ["ingestion_id"],
    )
    op.create_index(
        "ix_data_quality_checks_status", "data_quality_checks", ["status"]
    )


def downgrade() -> None:
    op.drop_index("ix_data_quality_checks_status", table_name="data_quality_checks")
    op.drop_index(
        "ix_data_quality_checks_ingestion_id", table_name="data_quality_checks"
    )
    op.drop_table("data_quality_checks")

    op.drop_index("ix_ingestion_errors_ingestion_id", table_name="ingestion_errors")
    op.drop_table("ingestion_errors")

    op.drop_index("ix_observations_quality_status", table_name="observations")
    op.drop_index("ix_observations_dataset_code", table_name="observations")
    op.drop_constraint("uq_observations_composite", "observations", type_="unique")
    op.create_unique_constraint(
        "uq_observations_natural",
        "observations",
        ["geo_id", "source_id", "metric", "period_start", "period_end", "vintage"],
    )
    op.drop_constraint("fk_observations_raw_asset_id", "observations", type_="foreignkey")
    for col_name in (
        "dimension_key",
        "is_derived",
        "processing_version",
        "raw_asset_id",
        "source_reference",
        "quality_score",
        "revision_status",
        "processed_at",
        "retrieved_at",
        "original_unit",
        "original_value",
        "period_frequency",
        "original_metric",
        "dataset_code",
    ):
        op.drop_column("observations", col_name)

    for col_name in (
        "execution_metadata",
        "processing_version",
        "warnings_count",
        "duplicates_skipped",
        "records_quarantined",
        "records_rejected",
        "records_accepted",
        "records_extracted",
        "records_downloaded",
        "records_discovered",
        "trigger_type",
        "dataset_code",
    ):
        op.drop_column("ingestion_runs", col_name)

    op.drop_index("ix_source_snapshots_source_dataset", table_name="source_snapshots")
    op.drop_index("ix_source_snapshots_checksum", table_name="source_snapshots")
    op.drop_table("source_snapshots")

    op.drop_index("ix_source_registry_code", table_name="source_registry")
    op.drop_table("source_registry")
