from __future__ import annotations

from conftest import SyncASGIClient

from app.db.session import DatabaseHealthReport
from app.services import system_service


def test_system_status_reports_connected_database_accurately(
    client: SyncASGIClient, monkeypatch
) -> None:
    fake_report = DatabaseHealthReport(
        connected=True,
        latency_ms=2.4,
        database_name="shadowgdp",
        postgis_enabled=True,
        postgis_version="3.4 USE_GEOS=1",
        pgcrypto_enabled=True,
        schema_initialized=True,
        tables_present=[
            "geo_units",
            "data_sources",
            "ingestion_runs",
            "observations",
            "model_runs",
            "estimates",
        ],
        geo_units_count=0,
        data_sources_count=0,
    )
    monkeypatch.setattr(system_service, "check_database_health", lambda: fake_report)

    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    data = response.json()

    assert data["backend_status"] == "online"
    assert data["database"]["connected"] is True
    assert data["database"]["status"] == "connected"
    assert data["database"]["postgis_enabled"] is True
    assert data["database"]["schema_initialized"] is True
    assert data["initialization_status"] == "foundation_ready"
    assert data["data_pipeline_status"] == "not_configured"

    module_labels = {m["key"]: m["label"] for m in data["modules"]}
    assert module_labels["data_integration"] == "Not configured"
    assert module_labels["seai"] == "Awaiting data"
    assert module_labels["nowcasting"] == "Not available"
    assert module_labels["forecasting"] == "Not initialized"
    assert module_labels["anomaly_detection"] == "Not initialized"


def test_system_status_reports_disconnected_database_honestly(
    client: SyncASGIClient, monkeypatch
) -> None:
    fake_report = DatabaseHealthReport(
        connected=False,
        latency_ms=None,
        database_name=None,
        postgis_enabled=False,
        postgis_version=None,
        pgcrypto_enabled=False,
        schema_initialized=False,
        tables_present=[],
        geo_units_count=None,
        data_sources_count=None,
        error="OperationalError: connection refused",
    )
    monkeypatch.setattr(system_service, "check_database_health", lambda: fake_report)

    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    data = response.json()

    assert data["database"]["connected"] is False
    assert data["database"]["status"] == "disconnected"
    assert "connection refused" in data["database"]["error"]
    assert data["initialization_status"] == "foundation_incomplete"


def test_system_components_endpoint(client: SyncASGIClient, monkeypatch) -> None:
    monkeypatch.setattr(
        system_service,
        "check_database_health",
        lambda: DatabaseHealthReport(
            connected=False,
            latency_ms=None,
            database_name=None,
            postgis_enabled=False,
            postgis_version=None,
            pgcrypto_enabled=False,
            schema_initialized=False,
            tables_present=[],
            geo_units_count=None,
            data_sources_count=None,
            error="offline",
        ),
    )
    response = client.get("/api/v1/system/components")
    assert response.status_code == 200
    payload = response.json()
    assert payload["project_name"] == "SHADOWGDP"
    assert len(payload["components"]) >= 5
