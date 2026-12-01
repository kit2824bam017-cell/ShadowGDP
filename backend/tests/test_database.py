from __future__ import annotations

import os

import pytest

from app.db.base import Base
from app.db.session import REQUIRED_TABLES, check_database_health, reset_engine


def test_sqlalchemy_metadata_registers_all_core_tables() -> None:
    registered = set(Base.metadata.tables.keys())
    assert set(REQUIRED_TABLES).issubset(registered)


def test_database_health_check_handles_unreachable_port(monkeypatch) -> None:
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", "59999")
    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "1")
    from app.core.config import get_settings

    get_settings.cache_clear()
    reset_engine()
    try:
        report = check_database_health()
        assert report.connected is False
        assert report.schema_initialized is False
        assert report.error is not None
    finally:
        get_settings.cache_clear()
        reset_engine()


@pytest.mark.skipif(
    os.getenv("SHADOWGDP_RUN_LIVE_DB_TESTS") != "1",
    reason="Set SHADOWGDP_RUN_LIVE_DB_TESTS=1 when PostgreSQL + PostGIS is running.",
)
def test_live_postgresql_postgis_connectivity() -> None:
    report = check_database_health()
    assert report.connected is True, report.error
    assert report.postgis_enabled is True
    assert report.pgcrypto_enabled is True
    assert report.schema_initialized is True
