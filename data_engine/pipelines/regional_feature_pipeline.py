from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings, get_data_engine_settings
from data_engine.pipelines.electricity_feature_pipeline import run_electricity_feature_pipeline
from data_engine.pipelines.official_indicator_pipeline import run_official_indicator_pipeline
from data_engine.pipelines.port_feature_pipeline import run_port_feature_pipeline


def run_regional_feature_pipeline(
    *,
    region: str = "TN",
    as_of_date: date | None = None,
    settings: DataEngineSettings | None = None,
    db: Session | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute all supported Milestone 3 feature pipelines for the target region."""
    cfg = settings or get_data_engine_settings()
    elec = run_electricity_feature_pipeline(
        as_of_date=as_of_date, settings=cfg, db=db, dry_run=dry_run
    )
    ports = run_port_feature_pipeline(
        as_of_date=as_of_date, settings=cfg, db=db, dry_run=dry_run
    )
    mospi = run_official_indicator_pipeline(
        as_of_date=as_of_date, settings=cfg, db=db, dry_run=dry_run
    )
    return {
        "region": region,
        "dry_run": dry_run,
        "pipelines": {
            "electricity": elec,
            "ports": ports,
            "official_indicators": mospi,
        },
    }
