from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest
from conftest import SyncASGIClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.observation import Observation
from app.models.source import DataSource, SourceSnapshot
from data_engine.core.config import DataEngineSettings
from data_engine.core.contracts import NormalizedObservation, RawAssetRecord
from data_engine.ingestion.base.provenance import ProvenanceRepository
from data_engine.validation.validation_engine import ValidationEngine


def _make_sqlite_session(tmp_path: Path) -> Session:
    from sqlalchemy import Text

    db_file = tmp_path / "test_ingestion.sqlite3"
    engine = create_engine(f"sqlite:///{db_file}")

    target_names = (
        "geo_units",
        "data_sources",
        "source_registry",
        "ingestion_runs",
        "source_snapshots",
        "observations",
        "ingestion_errors",
        "data_quality_checks",
    )
    target_tables = [Base.metadata.tables[n] for n in target_names]

    saved_defaults: list[tuple] = []
    saved_indexes: list[tuple] = []

    geo_table = Base.metadata.tables["geo_units"]
    orig_geo_indexes = set(geo_table.indexes)
    geo_table.indexes.clear()
    orig_boundary_type = geo_table.c.boundary.type
    orig_centroid_type = geo_table.c.centroid.type
    geo_table.c.boundary.type = Text()
    geo_table.c.centroid.type = Text()

    for tbl in target_tables:
        # Remove descending functional index expressions unsupported by SQLite CREATE INDEX
        bad_idx = {ix for ix in tbl.indexes if any("DESC" in str(expr) for expr in ix.expressions)}
        if bad_idx:
            saved_indexes.append((tbl, bad_idx))
            tbl.indexes.difference_update(bad_idx)
        for col in tbl.columns:
            if col.server_default is not None:
                saved_defaults.append((col, col.server_default))
                col.server_default = None

    try:
        Base.metadata.create_all(engine, tables=target_tables)
    finally:
        geo_table.c.boundary.type = orig_boundary_type
        geo_table.c.centroid.type = orig_centroid_type
        geo_table.indexes.update(orig_geo_indexes)
        for tbl, bad_idx in saved_indexes:
            tbl.indexes.update(bad_idx)
        for col, srv_def in saved_defaults:
            col.server_default = srv_def

    return sessionmaker(bind=engine, autocommit=False, autoflush=False)()


def test_provenance_idempotency_and_vintage_preservation(tmp_path: Path) -> None:
    db = _make_sqlite_session(tmp_path)
    repo = ProvenanceRepository(db)
    src = repo.ensure_source_registered("cea")
    run1 = repo.create_ingestion_run(src.id, "daily_generation_dgr2", "manual", "0.2.0")

    asset = RawAssetRecord(
        source_code="cea",
        dataset_code="daily_generation_dgr2",
        original_filename="dgr2-2026-11-27.xls",
        storage_path="raw/cea/daily_generation_dgr2/2026/11/dgr2-2026-11-27.xls",
        file_size=500,
        checksum_sha256="d" * 64,
    )
    snap1 = repo.upsert_snapshot(src.id, run1.id, asset)
    # Re-upserting identical checksum returns same snapshot without error
    snap2 = repo.upsert_snapshot(src.id, run1.id, asset)
    assert snap1.id == snap2.id

    obs = NormalizedObservation(
        source_code="cea",
        dataset_code="daily_generation_dgr2",
        geo_code="IND-TN",
        geo_name="Tamil Nadu",
        geo_type="state",
        metric="electricity_generation_daily",
        original_metric="Today's Actual (MU)",
        period_start=date(2026, 11, 27),
        period_end=date(2026, 11, 27),
        period_frequency="daily",
        value=200.0,
        original_value=200.0,
        unit="GWh",
        original_unit="MU",
    )
    reports = ValidationEngine().validate_batch([obs])
    inserted, dupes = repo.persist_validated_observations(
        source_id=src.id, ingestion_id=run1.id, snapshot_id=snap1.id, reports=reports
    )
    assert inserted == 1 and dupes == 0

    # Retry with exact same value -> skipped as duplicate
    inserted2, dupes2 = repo.persist_validated_observations(
        source_id=src.id, ingestion_id=run1.id, snapshot_id=snap1.id, reports=reports
    )
    assert inserted2 == 0 and dupes2 == 1

    # Revised value for same period -> preserved under separate revision vintage!
    revised_obs = obs.model_copy(update={"value": 205.5, "original_value": 205.5})
    reports_rev = ValidationEngine().validate_batch([revised_obs])
    inserted3, dupes3 = repo.persist_validated_observations(
        source_id=src.id, ingestion_id=run1.id, snapshot_id=snap1.id, reports=reports_rev
    )
    assert inserted3 == 1 and dupes3 == 0

    # Re-ingesting the same revised value again must be skipped as duplicate (idempotent)
    inserted4, dupes4 = repo.persist_validated_observations(
        source_id=src.id, ingestion_id=run1.id, snapshot_id=snap1.id, reports=reports_rev
    )
    assert inserted4 == 0 and dupes4 == 1
    db.commit()

    all_rows = db.scalars(select(Observation)).all()
    assert len(all_rows) == 2
    assert {r.revision_status for r in all_rows} == {"initial", "revised"}
    assert db.scalar(select(DataSource)) is not None
    assert len(db.scalars(select(SourceSnapshot)).all()) == 1
    db.close()


def test_real_downloaded_mospi_and_cea_end_to_end_db_pipeline(tmp_path: Path) -> None:
    """Verify full BaseConnector.run() -> SQLite DB persistence & 2nd-run idempotency
    using real downloaded raw files preserved in storage/raw/ (when present).
    """
    from data_engine.core.contracts import DiscoveredAsset, ExecutionMode
    from data_engine.ingestion.official_stats.mospi.connector import MospiConnector

    repo_root = Path(__file__).resolve().parents[2]
    real_iip = repo_root / "storage" / "raw" / "mospi" / "iip_monthly" / "2025" / "10" / "mospi_iip_2025_10.json"
    if not real_iip.exists():
        pytest.skip("Real raw MoSPI fixture not present in local storage/raw/")

    raw_bytes = real_iip.read_bytes()
    db = _make_sqlite_session(tmp_path)
    settings = DataEngineSettings(data_storage_root=str(tmp_path / "e2e_storage"))
    connector = MospiConnector(settings=settings, db=db)

    asset = DiscoveredAsset(
        source_code="mospi",
        dataset_code="iip_monthly",
        source_url="https://api.mospi.gov.in/api/iip/getIIPMonthly?base_year=2011-12&year=2025&month_code=10",
        filename="mospi_iip_2025_10.json",
        reference_period_start=date(2025, 10, 1),
        reference_period_end=date(2025, 10, 31),
        mime_type="application/json",
    )
    connector.discover_available_data = lambda **_: [asset]  # type: ignore[method-assign]
    connector.fetch = lambda _a: (raw_bytes, "application/json")  # type: ignore[method-assign]

    res1 = connector.run(mode=ExecutionMode.MANUAL, dataset_code="iip_monthly")
    assert res1.status == "completed"
    assert res1.records_accepted == 33
    assert res1.duplicates_skipped == 0

    # Second run of identical raw bytes must deduplicate both snapshot and all 33 observations
    res2 = connector.run(mode=ExecutionMode.INCREMENTAL, dataset_code="iip_monthly")
    assert res2.status == "completed"
    assert res2.files_downloaded == 0
    assert res2.records_accepted == 0
    assert res2.duplicates_skipped == 33
    assert len(db.scalars(select(Observation)).all()) == 33
    assert len(db.scalars(select(SourceSnapshot)).all()) == 1
    db.close()


def test_milestone2_api_endpoints(client: SyncASGIClient) -> None:
    ds_resp = client.get("/api/v1/data-sources")
    assert ds_resp.status_code == 200
    sources = ds_resp.json()
    assert sources["total"] == 4
    codes = {s["source_code"] for s in sources["items"]}
    assert codes == {"nasa_viirs", "cea", "mospi", "ports"}

    detail_resp = client.get("/api/v1/data-sources/cea")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["source"]["source_code"] == "cea"

    missing_resp = client.get("/api/v1/data-sources/unknown_src")
    assert missing_resp.status_code == 404

    runs_resp = client.get("/api/v1/ingestion/runs")
    assert runs_resp.status_code == 200

    obs_resp = client.get("/api/v1/observations?limit=10")
    assert obs_resp.status_code == 200

    dq_resp = client.get("/api/v1/data-quality/summary")
    assert dq_resp.status_code == 200

    cov_resp = client.get("/api/v1/data-coverage")
    assert cov_resp.status_code == 200

    # Backfill without confirm_backfill=true must be rejected with 400
    bf_reject = client.request(
        "POST",
        "/api/v1/ingestion/cea/backfill",
        json={
            "start_date": "2026-10-01",
            "end_date": "2026-10-31",
            "confirm_backfill": False,
        },
    )
    assert bf_reject.status_code == 400


@pytest.mark.skipif(
    os.getenv("SHADOWGDP_RUN_LIVE_SOURCE_TESTS") != "1",
    reason="Set SHADOWGDP_RUN_LIVE_SOURCE_TESTS=1 to test live external CEA/MoSPI/Ports downloads.",
)
def test_live_external_connectors_smoke(tmp_path: Path) -> None:
    from data_engine.core.contracts import ExecutionMode
    from data_engine.ingestion.official_stats.mospi.connector import MospiConnector

    settings = DataEngineSettings(data_storage_root=str(tmp_path / "live_storage"))
    res = MospiConnector(settings=settings).run(
        mode=ExecutionMode.MANUAL, dataset_code="iip_monthly", limit=1
    )
    assert res.status == "completed"
    assert res.records_accepted > 0
