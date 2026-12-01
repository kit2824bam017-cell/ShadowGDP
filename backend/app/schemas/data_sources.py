from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class DatasetSummary(BaseModel):
    dataset_code: str
    frequency: str
    snapshots_count: int = 0
    accepted_observations: int = 0
    earliest_period: date | None = None
    latest_period: date | None = None


class DataSourceSummary(BaseModel):
    source_code: str
    source_name: str
    provider: str
    source_type: str
    base_url: str
    access_method: str
    expected_frequency: str
    is_enabled: bool
    connection_status: str  # ready, auth_required, disabled, db_disconnected
    last_successful_ingestion: datetime | None = None
    latest_reference_period: date | None = None
    accepted_observations: int = 0
    quarantined_observations: int = 0
    rejected_observations: int = 0
    raw_file_count: int = 0
    latest_run_status: str | None = None
    latest_run_id: str | None = None
    quality_status: str = "no_data"
    warnings_count: int = 0
    datasets: list[str] = Field(default_factory=list)
    description: str
    license_info: str


class DataSourceDetailResponse(BaseModel):
    source: DataSourceSummary
    datasets: list[DatasetSummary]
    recent_snapshots: list[dict[str, Any]] = Field(default_factory=list)


class DataSourcesListResponse(BaseModel):
    items: list[DataSourceSummary]
    total: int
    db_connected: bool
    message: str
