from __future__ import annotations

import math
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pytest
import rasterio
from conftest import SyncASGIClient
from rasterio.transform import from_origin
from shapely.geometry import Point, Polygon
from sqlalchemy import Text, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.features import (
    FeatureDefinition,
    FeatureLineage,
    FeatureObservation,
    FeatureQualityCheck,
)
from app.models.geo import GeoUnit
from data_engine.core.config import DataEngineSettings
from data_engine.features.feature_builder import (
    safe_log1p,
    safe_percentage_change,
)
from data_engine.features.feature_lineage import (
    FeaturePersistenceManager,
    GeneratedFeatureRecord,
)
from data_engine.features.feature_registry import FEATURE_REGISTRY
from data_engine.features.feature_validator import validate_feature_value
from data_engine.geospatial.district_aggregation import (
    aggregate_district_daily_to_monthly,
    aggregate_raster_to_districts,
    classify_district_coverage,
)
from data_engine.geospatial.geometry_validator import validate_and_normalize_geometry
from data_engine.geospatial.raster_processor import (
    compute_viirs_raster_masks,
    load_vnp46a2_geotiff,
)
from data_engine.geospatial.spatial_index import SpatialIndex
from data_engine.geospatial.spatial_mapping import resolve_indicator_spatial_level
from data_engine.temporal.frequency_conversion import (
    aggregate_daily_observations_to_monthly,
)
from data_engine.temporal.temporal_alignment import (
    align_period_key,
    passes_as_of_filter,
)


def _make_m3_sqlite_session(tmp_path: Path) -> tuple[Session, sessionmaker[Session]]:
    db_file = tmp_path / "test_m3.sqlite3"
    engine = create_engine(f"sqlite:///{db_file}")

    target_names = (
        "geo_units",
        "boundary_datasets",
        "data_sources",
        "geospatial_processing_runs",
        "feature_definitions",
        "feature_observations",
        "feature_lineage",
        "feature_quality_checks",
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
        bad_idx = {
            ix
            for ix in tbl.indexes
            if any("DESC" in str(expr) for expr in ix.expressions)
        }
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
        for col, sdef in saved_defaults:
            col.server_default = sdef

    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return factory(), factory


def test_geometry_validation_repair_projected_area_and_spatial_index() -> None:
    # Self-intersecting bowtie polygon
    bowtie = Polygon([(80.0, 13.0), (80.2, 13.2), (80.2, 13.0), (80.0, 13.2)])
    assert not bowtie.is_valid

    res = validate_and_normalize_geometry(bowtie)
    assert res.status == "REPAIRED"
    assert res.was_repaired
    assert res.geometry is not None
    assert res.geometry.geom_type == "MultiPolygon"
    assert res.area_sq_km is not None and res.area_sq_km > 100.0
    assert res.centroid is not None

    # Clean square in Chennai vicinity (~11 km x 11 km)
    chennai_sq = Polygon([(80.2, 13.0), (80.3, 13.0), (80.3, 13.1), (80.2, 13.1)])
    clean_res = validate_and_normalize_geometry(chennai_sq)
    assert clean_res.status == "ACCEPTED"
    assert not clean_res.was_repaired
    assert 100.0 < (clean_res.area_sq_km or 0.0) < 140.0
    assert clean_res.geometry is not None

    idx = SpatialIndex([("IND-TN-CHENNAI", clean_res.geometry)])
    matches = idx.find_containing(Point(80.25, 13.05))
    assert matches == ["IND-TN-CHENNAI"]
    assert idx.find_containing(Point(77.0, 11.0)) == []


def test_spatial_mapping_preserves_native_resolution() -> None:
    assert resolve_indicator_spatial_level(source_code="cea", geo_code="IND-TN") == "state"
    assert (
        resolve_indicator_spatial_level(source_code="ports", geo_code="PORT-INMAA")
        == "major_port"
    )
    assert resolve_indicator_spatial_level(source_code="mospi", geo_code="IND") == "country"
    assert (
        resolve_indicator_spatial_level(source_code="nasa_viirs", geo_code="IND-TN-DIST-3302")
        == "district"
    )


def test_synthetic_viirs_raster_quality_filtering_and_district_aggregation(
    tmp_path: Path,
) -> None:
    # 4 cols x 2 rows starting at lon=80.0, lat=13.2, pixel size=0.1 deg.
    # Cols 0..1 fall in District A (lon 80.0..80.2), Cols 2..3 fall in District B (lon 80.2..80.4).
    transform = from_origin(80.0, 13.2, 0.1, 0.1)
    tif_path = tmp_path / "synthetic_vnp46a2.tif"

    ntl = np.array(
        [
            [10.0, 20.0, 30.0, 99.0],
            [30.0, 40.0, 50.0, 88.0],
        ],
        dtype=np.float32,
    )
    gap_filled = np.array(
        [
            [11.0, 21.0, 31.0, 41.0],
            [31.0, 41.0, 51.0, 61.0],
        ],
        dtype=np.float32,
    )
    # District A: all 4 pixels have QF=0 (HQ).
    # District B: 2 pixels have QF=0 (HQ), 2 pixels have QF=2 (gap-filled only -> 50% HQ).
    qf = np.array(
        [
            [0, 0, 0, 2],
            [0, 0, 0, 2],
        ],
        dtype=np.uint8,
    )
    cloud = np.array(
        [
            [0, 0, 0, 1 << 6],
            [0, 0, 0, 2 << 6],
        ],
        dtype=np.uint8,
    )
    snow = np.zeros((2, 4), dtype=np.uint8)

    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=2,
        width=4,
        count=5,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
    ) as dst:
        dst.write(ntl, 1)
        dst.write(gap_filled, 2)
        dst.write(qf.astype(np.float32), 3)
        dst.write(cloud.astype(np.float32), 4)
        dst.write(snow.astype(np.float32), 5)
        dst.descriptions = (
            "DNB_BRDF_Corrected_NTL",
            "Gap_Filled_DNB_BRDF_Corrected_NTL",
            "Mandatory_Quality_Flag",
            "QF_Cloud_Mask",
            "Snow_Flag",
        )

    masks = compute_viirs_raster_masks(
        direct_radiance=ntl,
        gap_filled_radiance=gap_filled,
        mandatory_qa=qf,
        qf_cloud_mask=cloud,
        snow_flag=snow,
    )
    assert masks.high_quality_pixels == 6
    assert masks.gap_filled_pixels == 2

    bundle = load_vnp46a2_geotiff(tif_path)
    dist_a = validate_and_normalize_geometry(
        Polygon([(80.0, 13.0), (80.2, 13.0), (80.2, 13.2), (80.0, 13.2)])
    ).geometry
    dist_b = validate_and_normalize_geometry(
        Polygon([(80.2, 13.0), (80.4, 13.0), (80.4, 13.2), (80.2, 13.2)])
    ).geometry
    assert dist_a is not None and dist_b is not None

    results = aggregate_raster_to_districts(
        districts=[
            ("IND-TN-DISTA", "District A", dist_a),
            ("IND-TN-DISTB", "District B", dist_b),
        ],
        direct_radiance=bundle["bands"]["DNB_BRDF_Corrected_NTL"],
        gap_filled_radiance=bundle["bands"]["Gap_Filled_DNB_BRDF_Corrected_NTL"],
        mandatory_qa=bundle["bands"]["Mandatory_Quality_Flag"],
        qf_cloud_mask=bundle["bands"]["QF_Cloud_Mask"],
        snow_flag=bundle["bands"]["Snow_Flag"],
        raster_transform=bundle["transform"],
    )
    assert len(results) == 2
    res_a = next(r for r in results if r.geo_code == "IND-TN-DISTA")
    res_b = next(r for r in results if r.geo_code == "IND-TN-DISTB")

    # Pixel-centre assignment: 4 pixels in A, 4 pixels in B (no double counting)
    assert res_a.total_pixels == 4
    assert res_a.valid_pixels == 4
    assert res_a.mean_radiance == pytest.approx(25.0)
    assert res_a.median_radiance == pytest.approx(25.0)
    assert (
        classify_district_coverage(
            valid_pixel_pct=res_a.valid_pixel_percentage, valid_days=1
        )
        == "VALID"
    )

    # District B has 2/4 = 50% HQ pixels; high-quality zonal mean excludes gap-filled QF=2 pixels
    assert res_b.total_pixels == 4
    assert res_b.valid_pixels == 2
    assert res_b.mean_radiance == pytest.approx(40.0)
    assert (
        classify_district_coverage(valid_pixel_pct=20.0, valid_days=1)
        == "LOW_COVERAGE"
    )
    assert (
        classify_district_coverage(valid_pixel_pct=5.0, valid_days=1)
        == "INSUFFICIENT_DATA"
    )

    # Daily-to-monthly aggregation over synthetic valid days
    monthly = aggregate_district_daily_to_monthly(
        [(date(2026, 10, d), res_a) for d in range(1, 26)]
    )
    assert len(monthly) == 1
    assert monthly[0].availability_status == "VALID"
    assert monthly[0].mean_radiance == pytest.approx(25.0)


def test_temporal_alignment_lookahead_and_derived_features() -> None:
    assert align_period_key(date(2026, 10, 15), "monthly")[0] == "2026-10"
    assert align_period_key(date(2026, 7, 1), "quarterly")[0] == "FY2026-27-Q2"
    assert align_period_key(date(2026, 10, 15), "daily")[0] == "2026-10-15"

    assert passes_as_of_filter(
        period_end=date(2026, 10, 31),
        published_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
        as_of_date=date(2026, 11, 1),
    ) is False
    assert passes_as_of_filter(
        period_end=date(2026, 10, 31),
        published_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        as_of_date=date(2026, 11, 5),
    ) is True

    agg = aggregate_daily_observations_to_monthly(
        [
            {
                "source_code": "cea",
                "dataset_code": "daily_generation_dgr2",
                "geo_code": "IND-TN",
                "geo_name": "Tamil Nadu",
                "geo_type": "state",
                "metric": "energy_generation",
                "period_frequency": "daily",
                "period_start": date(2026, 10, d),
                "period_end": date(2026, 10, d),
                "value": float(d),
                "unit": "MU",
                "quality_status": "ACCEPTED",
            }
            for d in range(1, 26)
        ],
        agg_method="mean",
        min_coverage_pct=70.0,
    )
    assert len(agg) == 1
    assert agg[0].availability_status == "AVAILABLE"
    assert agg[0].coverage_percentage == pytest.approx(25 / 31 * 100.0, rel=1e-2)

    low_agg = aggregate_daily_observations_to_monthly(
        [
            {
                "source_code": "cea",
                "dataset_code": "daily_generation_dgr2",
                "geo_code": "IND-TN",
                "geo_name": "Tamil Nadu",
                "geo_type": "state",
                "metric": "energy_generation",
                "period_frequency": "daily",
                "period_start": date(2026, 10, d),
                "period_end": date(2026, 10, d),
                "value": float(d),
                "unit": "MU",
                "quality_status": "ACCEPTED",
            }
            for d in range(1, 5)
        ],
        agg_method="mean",
        min_coverage_pct=70.0,
    )
    assert len(low_agg) == 1
    assert low_agg[0].availability_status == "LOW_COVERAGE"

    assert safe_log1p(0.0) == (0.0, None)
    log_val, log_err = safe_log1p(9.0)
    assert log_err is None and log_val == pytest.approx(math.log1p(9.0))
    neg_val, neg_err = safe_log1p(-1.0)
    assert neg_val is None and neg_err is not None
    zero_val, zero_err = safe_percentage_change(100.0, 0.0)
    assert zero_val is None and zero_err == "zero_denominator"
    pct_val, pct_err = safe_percentage_change(110.0, 100.0)
    assert pct_err is None and pct_val == pytest.approx(10.0)


def test_feature_sqlite_persistence_lineage_and_api_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session, _ = _make_m3_sqlite_session(tmp_path)

    # Seed Tamil Nadu district & Major Port + feature definition + observation in SQLite
    geo_dist = GeoUnit(
        code="IND-TN-CHENNAI",
        name="Chennai",
        normalized_name="chennai",
        geo_type="district",
        level="district",
        country_code="IND",
        state_code="IND-TN",
        district_code="3302",
        area_sq_km=426.0,
        boundary_source="geoBoundaries",
        boundary_vintage="2021",
        boundary_version="1.0.0",
    )
    geo_port = GeoUnit(
        code="PORT-CHENNAI",
        name="Chennai Port",
        normalized_name="chennai port",
        geo_type="major_port",
        level="major_port",
        country_code="IND",
        state_code="IND-TN",
        boundary_source="IPA / MoPSW",
        boundary_vintage="2026",
        boundary_version="1.0.0",
    )
    session.add_all([geo_dist, geo_port])
    session.commit()

    settings = DataEngineSettings(storage_root=str(tmp_path / "storage"))
    manager = FeaturePersistenceManager(settings=settings, db=session)
    spec = FEATURE_REGISTRY["PORT_MONTHLY_CARGO"]
    validation = validate_feature_value(
        spec=spec,
        geo_type="major_port",
        value=4125.5,
        availability_status="AVAILABLE",
        coverage_percentage=100.0,
        unit="thousand_tonnes",
    )
    candidate = GeneratedFeatureRecord(
        feature_code="PORT_MONTHLY_CARGO",
        geo_code="PORT-CHENNAI",
        geo_name="Chennai Port",
        geo_type="major_port",
        period_start=date(2026, 10, 1),
        period_end=date(2026, 10, 31),
        original_frequency="monthly",
        aligned_period="2026-10",
        alignment_method="native_monthly",
        alignment_version="1.0.0",
        availability_status="AVAILABLE",
        value=4125.5,
        unit="thousand_tonnes",
        coverage_percentage=100.0,
        feature_version="1.0.0",
        validation=validation,
        source_observation_ids=["obs-port-1"],
        source_snapshot_ids=["sha256-abc"],
        transformation="identity",
        transformation_version="1.0.0",
        metadata={"port": "Chennai"},
    )

    first = manager.persist_batch(
        run_type="feature_build_ports",
        source_dataset="ports",
        records=[candidate],
        dry_run=False,
    )
    assert first["inserted"] == 1
    assert first["duplicates_skipped"] == 0

    second = manager.persist_batch(
        run_type="feature_build_ports",
        source_dataset="ports",
        records=[candidate],
        dry_run=False,
    )
    assert second["inserted"] == 0
    assert second["duplicates_skipped"] == 1

    saved_obs = session.scalar(select(FeatureObservation))
    assert saved_obs is not None
    assert session.scalar(select(FeatureDefinition)) is not None
    assert session.scalar(select(FeatureLineage)) is not None
    assert len(FEATURE_REGISTRY) >= 14

    # Wire get_db override and test FastAPI M3 endpoints
    def _override_get_db():
        yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        client = SyncASGIClient(app)
        assert client.get("/api/v1/features").status_code == 200
        obs_resp = client.get("/api/v1/features/observations")
        assert obs_resp.status_code == 200
        body = obs_resp.json()
        assert body["total"] >= 1
        obs_id = body["items"][0]["id"]

        lin_resp = client.get(f"/api/v1/features/lineage/{obs_id}")
        assert lin_resp.status_code == 200
        assert lin_resp.json()["lineage"]["source_dataset"] == "ports"

        qual_resp = client.get("/api/v1/features/quality/summary")
        assert qual_resp.status_code == 200
        assert qual_resp.json()["total_observations"] >= 1

        geo_resp = client.get("/api/v1/geography/districts?state_code=IND-TN")
        assert geo_resp.status_code == 200
        assert geo_resp.json()["total"] >= 1

        cov_resp = client.get("/api/v1/geography/coverage")
        assert cov_resp.status_code == 200

        viirs_cov = client.get("/api/v1/geospatial/viirs/coverage")
        assert viirs_cov.status_code == 200

        runs_resp = client.get("/api/v1/geospatial/runs")
        assert runs_resp.status_code == 200
    finally:
        app.dependency_overrides.clear()
        session.close()
