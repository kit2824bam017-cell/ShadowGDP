from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from data_engine.core.config import DataEngineSettings
from data_engine.core.contracts import ExecutionMode, RawAssetRecord
from data_engine.ingestion.electricity.cea.normalizer import CeaNormalizer
from data_engine.ingestion.official_stats.mospi.normalizer import MospiNormalizer
from data_engine.ingestion.official_stats.mospi.parser import MospiJsonParser
from data_engine.ingestion.satellite.viirs.aggregation import (
    DailyViirsSummary,
    aggregate_daily_to_monthly,
)
from data_engine.ingestion.satellite.viirs.connector import ViirsConnector
from data_engine.ingestion.satellite.viirs.quality import (
    decode_qf_cloud_mask,
    evaluate_pixel_quality,
)
from data_engine.ingestion.shipping.ports.normalizer import PortsNormalizer


def test_viirs_missing_credentials_returns_auth_required(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "no_creds_home")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)

    settings = DataEngineSettings(data_storage_root=str(tmp_path / "storage"))
    connector = ViirsConnector(settings=settings)
    result = connector.run(mode=ExecutionMode.MANUAL)
    assert result.status == "auth_required"
    assert result.records_accepted == 0
    assert any("credentials" in e.lower() for e in result.errors)


def test_viirs_quality_flags_and_monthly_aggregation() -> None:
    # Bit 0=0 (night), bits 6-7=0 (confident clear) => 0b00000000 = 0
    clear = decode_qf_cloud_mask(0b00000000)
    assert clear.is_daytime is False
    assert clear.cloud_detected is False

    # Bit 0=0 (night), bits 6-7=3 (confident cloudy) => 0b11000000 = 192
    cloudy = decode_qf_cloud_mask(0b11000000)
    assert cloudy.cloud_detected is True

    usable, is_direct, _ = evaluate_pixel_quality(
        mandatory_quality_flag=0, qf_cloud_mask=0, snow_flag=0
    )
    assert usable is True and is_direct is True

    usable_gf, is_direct_gf, reason = evaluate_pixel_quality(
        mandatory_quality_flag=2, qf_cloud_mask=192, snow_flag=0
    )
    assert usable_gf is True and is_direct_gf is False
    assert "cloud" in reason or "gap_filled" in reason

    # Synthetic test fixture for daily -> monthly aggregation
    daily = [
        DailyViirsSummary(
            observation_date=date(2026, 10, 1),
            geo_code="IND-TN",
            geo_name="Tamil Nadu",
            geo_type="state",
            direct_mean_radiance=4.0,
            gap_filled_mean_radiance=4.2,
            direct_median_radiance=2.0,
            gap_filled_median_radiance=2.1,
            direct_p90_radiance=10.0,
            valid_pixel_count=80,
            high_quality_pixel_count=60,
            total_pixel_count=100,
        ),
        DailyViirsSummary(
            observation_date=date(2026, 10, 2),
            geo_code="IND-TN",
            geo_name="Tamil Nadu",
            geo_type="state",
            direct_mean_radiance=6.0,
            gap_filled_mean_radiance=5.8,
            direct_median_radiance=3.0,
            gap_filled_median_radiance=2.9,
            direct_p90_radiance=12.0,
            valid_pixel_count=90,
            high_quality_pixel_count=70,
            total_pixel_count=100,
        ),
    ]
    monthly = aggregate_daily_to_monthly(daily)
    assert len(monthly) == 1
    assert monthly[0]["direct_mean_radiance"] == 5.0
    assert monthly[0]["pixel_coverage_pct"] == 85.0
    assert monthly[0]["high_quality_coverage_pct"] == 65.0


def test_cea_normalizer_preserves_state_vs_region() -> None:
    asset = RawAssetRecord(
        source_code="cea",
        dataset_code="daily_generation_dgr2",
        original_filename="dgr2-2026-11-27.xls",
        storage_path="raw/cea/daily_generation_dgr2/2026/11/dgr2-2026-11-27.xls",
        file_size=100,
        checksum_sha256="a" * 64,
    )
    extracted = [
        {
            "report_kind": "dgr2",
            "report_date": "2026-11-27",
            "geo_label": "SOUTHERN",
            "geo_level": "power_region",
            "sector": "ALL",
            "fuel_type": "ALL",
            "monitored_capacity_mw": 71858.99,
            "daily_actual_mu": 812.87,
        },
        {
            "report_kind": "dgr2",
            "report_date": "2026-11-27",
            "geo_label": "TAMIL NADU",
            "geo_level": "state",
            "sector": "ALL",
            "fuel_type": "ALL",
            "monitored_capacity_mw": 15200.0,
            "daily_actual_mu": 215.4,
        },
    ]
    obs = CeaNormalizer().normalize(extracted, asset)
    geo_codes = {o.geo_code for o in obs}
    assert geo_codes == {"IND-REG-SOUTH", "IND-TN"}


def test_mospi_preserves_base_years_and_price_basis() -> None:
    payload = {
        "data": [
            {
                "base_year": "2022-23",
                "series": "Current",
                "year": "2024-25",
                "indicator": "Gross Value Added",
                "frequency": "Quarterly",
                "revision": None,
                "industry": "Manufacturing",
                "quarter": "Q1",
                "current_price": "100000",
                "constant_price": "92000",
                "unit": "₹ Crore",
            },
            {
                "base_year": "2011-12",
                "series": "Current",
                "year": "2024-25",
                "indicator": "Gross Value Added",
                "frequency": "Quarterly",
                "revision": "First Revised",
                "industry": "Manufacturing",
                "quarter": "Q1",
                "current_price": "98000",
                "constant_price": "51000",
                "unit": "₹ Crore",
            },
        ]
    }
    asset = RawAssetRecord(
        source_code="mospi",
        dataset_code="nas_gdp_gva",
        original_filename="mospi_nas_gva_2024-25.json",
        storage_path="raw/mospi/nas_gdp_gva/2024/04/mospi_nas_gva_2024-25.json",
        file_size=500,
        checksum_sha256="b" * 64,
    )
    parsed = MospiJsonParser().parse(json.dumps(payload).encode("utf-8"), asset)
    obs = MospiNormalizer().normalize(parsed, asset)
    assert len(obs) == 4  # 2 base years x (constant + current)
    vintages = {o.vintage for o in obs}
    assert "base_2022-23_initial" in vintages
    assert "base_2011-12_First Revised" in vintages


def test_ports_normalizer_maps_tamil_nadu_ports() -> None:
    asset = RawAssetRecord(
        source_code="ports",
        dataset_code="major_ports_monthly_cargo",
        original_filename="Cargo_handled_at_Major_Ports_October_2026.pdf",
        storage_path="raw/ports/major_ports_monthly_cargo/2026/10/sample.pdf",
        file_size=1024,
        checksum_sha256="c" * 64,
    )
    extracted = [
        {
            "table_kind": "port_wise",
            "page": 9,
            "port_name": "Chennai",
            "traffic_type": "Total",
            "value": 4500000.0,
            "unit": "Tonnes",
            "period_start": "2026-10-01",
            "period_end": "2026-10-31",
            "revision_status": "advance",
        },
        {
            "table_kind": "port_wise",
            "page": 9,
            "port_name": "V.O.C.",
            "traffic_type": "Overseas",
            "value": 2800000.0,
            "unit": "Tonnes",
            "period_start": "2026-10-01",
            "period_end": "2026-10-31",
            "revision_status": "advance",
        },
    ]
    obs = PortsNormalizer().normalize(extracted, asset)
    assert [o.geo_code for o in obs] == ["PORT-INMAA", "PORT-INTUT"]
    assert obs[0].unit == "MMT"
    assert obs[0].value == 4.5
