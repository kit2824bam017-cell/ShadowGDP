from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class IngestionRunRead(BaseModel):
    id: str
    source_code: str
    source_name: str
    dataset_code: str | None = None
    trigger_type: str
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    records_discovered: int = 0
    records_downloaded: int = 0
    records_extracted: int = 0
    records_accepted: int = 0
    records_rejected: int = 0
    records_quarantined: int = 0
    duplicates_skipped: int = 0
    warnings_count: int = 0
    duration_seconds: float | None = None
    error_message: str | None = None
    execution_metadata: dict[str, Any] = Field(default_factory=dict)


class IngestionRunsResponse(BaseModel):
    items: list[IngestionRunRead]
    total: int
    db_connected: bool


class TriggerIngestionRequest(BaseModel):
    dataset_code: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    limit: int = Field(default=1, ge=1, le=30)


class TriggerBackfillRequest(BaseModel):
    start_date: date
    end_date: date
    dataset_code: str | None = None
    limit_per_chunk: int = Field(default=2, ge=1, le=31)
    confirm_backfill: bool = Field(
        default=False,
        description="Must be true to enqueue an expensive historical backfill.",
    )


class IngestionJobAcceptedResponse(BaseModel):
    job_id: str
    source_code: str
    trigger_type: str
    status: str
    message: str
