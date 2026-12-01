from __future__ import annotations

import calendar
from datetime import date

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings
from data_engine.core.contracts import ExecutionMode, IngestionResult
from data_engine.pipelines.runner import execute_connector


def generate_monthly_chunks(start_date: date, end_date: date) -> list[tuple[date, date]]:
    """Split a date range into inclusive calendar-month chunks for resumable backfill."""
    if start_date > end_date:
        return []
    chunks: list[tuple[date, date]] = []
    cursor = date(start_date.year, start_date.month, 1)
    while cursor <= end_date:
        last_day = calendar.monthrange(cursor.year, cursor.month)[1]
        chunk_start = max(start_date, cursor)
        chunk_end = min(end_date, date(cursor.year, cursor.month, last_day))
        chunks.append((chunk_start, chunk_end))
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return chunks


def run_historical_backfill(
    source_code: str,
    *,
    start_date: date,
    end_date: date,
    dataset_code: str | None = None,
    limit_per_chunk: int | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
) -> list[IngestionResult]:
    """Execute chunked historical backfill across `[start_date, end_date]`."""
    results: list[IngestionResult] = []
    chunks = generate_monthly_chunks(start_date, end_date)
    for chunk_start, chunk_end in chunks:
        res = execute_connector(
            source_code,
            mode=ExecutionMode.HISTORICAL_BACKFILL,
            start_date=chunk_start,
            end_date=chunk_end,
            dataset_code=dataset_code,
            limit=limit_per_chunk,
            settings=settings,
            db=db,
        )
        results.append(res)
    return results
