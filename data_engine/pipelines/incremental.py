from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings
from data_engine.core.contracts import ExecutionMode, IngestionResult
from data_engine.pipelines.runner import execute_connector


def run_incremental_ingestion(
    source_code: str,
    *,
    dataset_code: str | None = None,
    since_date: date | None = None,
    limit: int | None = 5,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
) -> IngestionResult:
    """Discover newly published assets/periods and persist without duplicates."""
    return execute_connector(
        source_code,
        mode=ExecutionMode.INCREMENTAL,
        start_date=since_date,
        end_date=None,
        dataset_code=dataset_code,
        limit=limit,
        settings=settings,
        db=db,
    )
