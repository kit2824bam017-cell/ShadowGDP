from __future__ import annotations

from datetime import date
from pathlib import Path

from data_engine.core.contracts import NormalizedObservation, ValidationOutcome
from data_engine.preprocessing.cleaning import parse_numeric
from data_engine.preprocessing.dates import (
    indian_fy_quarter_bounds,
    parse_indian_financial_year,
    parse_month_year_text,
)
from data_engine.preprocessing.geography import resolve_geography
from data_engine.preprocessing.units import normalize_unit
from data_engine.storage.checksum import sha256_bytes
from data_engine.storage.raw_storage import LocalRawStorage, sanitize_filename
from data_engine.validation.validation_engine import ValidationEngine


def test_raw_storage_deduplicates_identical_and_preserves_revised(tmp_path: Path) -> None:
    storage = LocalRawStorage(tmp_path)
    content_v1 = b"port,cargo\nChennai,1000\n"
    rec1 = storage.save_raw(
        source_code="ports",
        dataset_code="major_ports_monthly_cargo",
        filename="../../evil/report.csv",
        content=content_v1,
        reference_period_start=date(2026, 10, 1),
    )
    assert rec1.already_existed is False
    assert rec1.checksum_sha256 == sha256_bytes(content_v1)
    assert ".." not in rec1.storage_path
    assert (tmp_path / rec1.storage_path).exists()

    # Exact duplicate -> reused, not duplicated
    rec_dup = storage.save_raw(
        source_code="ports",
        dataset_code="major_ports_monthly_cargo",
        filename="report.csv",
        content=content_v1,
        reference_period_start=date(2026, 10, 1),
    )
    assert rec_dup.already_existed is True
    assert rec_dup.storage_path == rec1.storage_path

    # Revised bytes under same filename -> preserved alongside v1
    content_v2 = b"port,cargo\nChennai,1250\n"
    rec_v2 = storage.save_raw(
        source_code="ports",
        dataset_code="major_ports_monthly_cargo",
        filename="report.csv",
        content=content_v2,
        reference_period_start=date(2026, 10, 1),
    )
    assert rec_v2.already_existed is False
    assert rec_v2.storage_path != rec1.storage_path
    assert (tmp_path / rec_v2.storage_path).exists()
    assert sanitize_filename("../../../etc/passwd") == "passwd"


def test_units_dates_cleaning_and_geography() -> None:
    assert normalize_unit(120.5, "MU").unit == "GWh"
    assert normalize_unit(120.5, "MU").value == 120.5
    tonnes_conv = normalize_unit(2_000_000.0, "Tonnes")
    assert tonnes_conv.unit == "MMT"
    assert tonnes_conv.value == 2.0
    assert tonnes_conv.original_unit == "Tonnes"

    assert parse_indian_financial_year("2024-25") == (date(2024, 4, 1), date(2025, 3, 31))
    assert indian_fy_quarter_bounds("2024-25", "Q4") == (date(2025, 1, 1), date(2025, 3, 31))
    assert parse_month_year_text("October, 2026") == (date(2026, 10, 1), date(2026, 10, 31))

    assert parse_numeric("1,234.5*") == 1234.5
    assert parse_numeric("Nil") is None
    assert parse_numeric(float("nan")) is None

    assert resolve_geography("TAMIL NADU").geo_code == "IND-TN"  # type: ignore[union-attr]
    assert resolve_geography("SOUTHERN").geo_code == "IND-REG-SOUTH"  # type: ignore[union-attr]
    assert resolve_geography("V.O.C.").geo_code == "PORT-INTUT"  # type: ignore[union-attr]
    assert resolve_geography("UNKNOWN REGION XYZ") is None


def test_validation_engine_outcomes() -> None:
    engine = ValidationEngine()

    valid_obs = NormalizedObservation(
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
        value=210.5,
        original_value=210.5,
        unit="GWh",
        original_unit="MU",
    )
    assert engine.validate_observation(valid_obs).outcome == ValidationOutcome.ACCEPTED

    negative_obs = valid_obs.model_copy(update={"value": -5.0})
    assert engine.validate_observation(negative_obs).outcome == ValidationOutcome.REJECTED

    unresolved_obs = valid_obs.model_copy(update={"geo_code": "UNRESOLVED"})
    assert engine.validate_observation(unresolved_obs).outcome == ValidationOutcome.QUARANTINED

    low_cov_viirs = valid_obs.model_copy(
        update={
            "source_code": "nasa_viirs",
            "metric": "ntl_mean_radiance",
            "unit": "nW/cm2/sr",
            "metadata": {"pixel_coverage_pct": 35.0},
        }
    )
    assert (
        engine.validate_observation(low_cov_viirs).outcome
        == ValidationOutcome.ACCEPTED_WITH_WARNINGS
    )
