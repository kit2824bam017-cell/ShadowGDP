from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ExecutionMode(str, Enum):
    HISTORICAL_BACKFILL = "backfill"
    INCREMENTAL = "incremental"
    MANUAL = "manual"
    SCHEDULED = "scheduled"
    RETRY = "retry"


class ValidationOutcome(str, Enum):
    ACCEPTED = "ACCEPTED"
    ACCEPTED_WITH_WARNINGS = "ACCEPTED_WITH_WARNINGS"
    QUARANTINED = "QUARANTINED"
    REJECTED = "REJECTED"


class DiscoveredAsset(BaseModel):
    """Remote dataset or file discovered during source probing."""

    source_code: str
    dataset_code: str
    source_url: str
    filename: str
    publication_date: date | None = None
    reference_period_start: date | None = None
    reference_period_end: date | None = None
    vintage: str = "initial"
    mime_type: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RawAssetRecord(BaseModel):
    """Immutable metadata describing a locally archived raw source snapshot."""

    snapshot_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    source_code: str
    dataset_code: str
    source_url: str | None = None
    original_filename: str
    storage_path: str
    mime_type: str | None = None
    file_size: int
    checksum_sha256: str
    publication_date: date | None = None
    reference_period_start: date | None = None
    reference_period_end: date | None = None
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    vintage: str = "initial"
    already_existed: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class NormalizedObservation(BaseModel):
    """Canonical Milestone 2 observation contract produced by all connectors."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    source_code: str
    dataset_code: str
    geo_code: str
    geo_name: str
    geo_type: str
    metric: str
    original_metric: str
    period_start: date
    period_end: date
    period_frequency: str
    value: float | None = None
    original_value: float | None = None
    unit: str
    original_unit: str
    published_at: datetime | None = None
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    processed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    vintage: str = "initial"
    revision_status: str = "initial"
    quality_status: ValidationOutcome = ValidationOutcome.ACCEPTED
    quality_score: float | None = None
    source_reference: str | None = None
    raw_asset_id: uuid.UUID | None = None
    processing_version: str = "0.2.0"
    is_derived: bool = False
    dimension_key: str = "default"
    metadata: dict[str, Any] = Field(default_factory=dict)


class QualityCheckRecord(BaseModel):
    """Individual validation check result for auditability."""

    check_name: str
    status: str  # PASSED, WARNING, QUARANTINED, FAILED
    severity: str  # info, warning, error
    expected_condition: str | None = None
    actual_result: str | None = None
    record_reference: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class IngestionResult(BaseModel):
    """Standardized summary returned by every connector execution."""

    source_code: str
    dataset_code: str | None = None
    ingestion_run_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    execution_mode: ExecutionMode = ExecutionMode.MANUAL
    status: str = "completed"  # completed, partial, failed, auth_required
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    files_discovered: int = 0
    files_downloaded: int = 0
    records_extracted: int = 0
    records_accepted: int = 0
    records_rejected: int = 0
    records_quarantined: int = 0
    duplicates_skipped: int = 0
    warnings_count: int = 0
    duration_seconds: float = 0.0
    coverage_start: date | None = None
    coverage_end: date | None = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    snapshots: list[RawAssetRecord] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
