from __future__ import annotations

import threading
from datetime import date

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings, get_data_engine_settings
from data_engine.core.contracts import ExecutionMode, IngestionResult
from data_engine.core.exceptions import ConfigurationError
from data_engine.ingestion.base.connector import BaseConnector
from data_engine.ingestion.electricity.cea.connector import CeaConnector
from data_engine.ingestion.official_stats.mospi.connector import MospiConnector
from data_engine.ingestion.satellite.viirs.connector import ViirsConnector
from data_engine.ingestion.shipping.ports.connector import PortsConnector

_SOURCE_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _get_source_lock(lock_key: str) -> threading.Lock:
    with _LOCKS_GUARD:
        if lock_key not in _SOURCE_LOCKS:
            _SOURCE_LOCKS[lock_key] = threading.Lock()
        return _SOURCE_LOCKS[lock_key]


def build_connector(
    source_code: str,
    *,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
) -> BaseConnector:
    """Instantiate the connector for a registered source_code."""
    cfg = settings or get_data_engine_settings()
    code = source_code.strip().lower()
    if code == "nasa_viirs":
        return ViirsConnector(settings=cfg, db=db)
    if code == "cea":
        return CeaConnector(settings=cfg, db=db)
    if code == "mospi":
        return MospiConnector(settings=cfg, db=db)
    if code == "ports":
        return PortsConnector(settings=cfg, db=db)
    raise ConfigurationError(f"Unknown data source code: {source_code!r}")


def execute_connector(
    source_code: str,
    *,
    mode: ExecutionMode = ExecutionMode.MANUAL,
    start_date: date | None = None,
    end_date: date | None = None,
    dataset_code: str | None = None,
    limit: int | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
) -> IngestionResult:
    """Execute a source connector under an exclusive per-source/dataset lock."""
    lock_key = f"{source_code}:{dataset_code or 'all'}"
    lock = _get_source_lock(lock_key)
    if not lock.acquire(blocking=False):
        raise ConfigurationError(
            f"An ingestion job for {lock_key} is already running."
        )
    try:
        connector = build_connector(source_code, settings=settings, db=db)
        return connector.run(
            mode=mode,
            start_date=start_date,
            end_date=end_date,
            dataset_code=dataset_code,
            limit=limit,
        )
    finally:
        lock.release()
