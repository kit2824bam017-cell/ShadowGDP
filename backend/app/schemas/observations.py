from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class ObservationRead(BaseModel):
    id: str
    source_code: str
    dataset_code: str
    geo_code: str
    geo_name: str
    geo_type: str
    metric: str
    original_metric: str | None = None
    period_start: date
    period_end: date
    period_frequency: str
    value: float | None = None
    original_value: float | None = None
    unit: str
    original_unit: str | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    processed_at: datetime | None = None
    vintage: str
    revision_status: str
    quality_status: str
    is_derived: bool
    dimension_key: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ObservationsListResponse(BaseModel):
    items: list[ObservationRead]
    total: int
    limit: int
    offset: int
    db_connected: bool


class DataQualityCheckRead(BaseModel):
    id: str
    ingestion_id: str
    observation_id: str | None = None
    check_name: str
    status: str
    severity: str
    expected_condition: str | None = None
    actual_result: str | None = None
    checked_at: datetime


class DataQualitySummaryResponse(BaseModel):
    total_accepted: int = 0
    total_accepted_with_warnings: int = 0
    total_quarantined: int = 0
    total_rejected: int = 0
    total_duplicates_skipped: int = 0
    total_warnings: int = 0
    by_source: list[dict[str, Any]] = Field(default_factory=list)
    db_connected: bool = False


class DataCoverageItem(BaseModel):
    source_code: str
    dataset_code: str
    frequency: str
    first_available_period: date | None = None
    latest_available_period: date | None = None
    accepted_observations: int = 0
    geographic_coverage: list[str] = Field(default_factory=list)
    last_updated_at: datetime | None = None


class DataCoverageResponse(BaseModel):
    items: list[DataCoverageItem]
    db_connected: bool
