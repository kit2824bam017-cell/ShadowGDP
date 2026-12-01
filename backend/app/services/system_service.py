from __future__ import annotations

import uuid
from collections import deque
from datetime import datetime, timezone

from app.core.config import Settings
from app.db.session import DatabaseHealthReport, check_database_health
from app.schemas.system import (
    ComponentMetadata,
    DatabaseStatus,
    HealthResponse,
    IntelligenceModuleStatus,
    SetupProgressItem,
    SystemComponentsResponse,
    SystemEvent,
    SystemStatusResponse,
)

_MAX_EVENTS = 50
_events_buffer: deque[SystemEvent] = deque(maxlen=_MAX_EVENTS)
_last_db_connected: bool | None = None


def record_system_event(
    level: str,
    source: str,
    message: str,
) -> SystemEvent:
    """Append a real runtime event to the in-memory ring buffer."""
    event = SystemEvent(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        level=level,  # type: ignore[arg-type]
        source=source,
        message=message,
    )
    _events_buffer.appendleft(event)
    return event


def clear_system_events() -> None:
    """Reset the in-memory event buffer (intended for isolated unit tests)."""
    global _last_db_connected
    _events_buffer.clear()
    _last_db_connected = None


def build_health_response(settings: Settings) -> HealthResponse:
    """Construct the `/api/v1/health` payload."""
    return HealthResponse(
        project_name=settings.app_name,
        status="ok",
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
    )


def _track_db_transition(report: DatabaseHealthReport) -> None:
    global _last_db_connected
    if _last_db_connected is None or _last_db_connected != report.connected:
        if report.connected:
            record_system_event(
                level="info",
                source="database",
                message=(
                    f"Connected to PostgreSQL ({report.database_name}); "
                    f"PostGIS={'enabled' if report.postgis_enabled else 'disabled'}, "
                    f"schema={'initialized' if report.schema_initialized else 'pending'}."
                ),
            )
        else:
            record_system_event(
                level="warning",
                source="database",
                message=f"Database unreachable: {report.error or 'connection failed'}.",
            )
        _last_db_connected = report.connected


def build_system_status(settings: Settings) -> SystemStatusResponse:
    """Probe live dependencies and assemble the full `/api/v1/system/status` response."""
    report = check_database_health()
    _track_db_transition(report)

    db_status = DatabaseStatus(
        status="connected" if report.connected else "disconnected",
        connected=report.connected,
        latency_ms=report.latency_ms,
        database_name=report.database_name,
        postgis_enabled=report.postgis_enabled,
        postgis_version=report.postgis_version,
        pgcrypto_enabled=report.pgcrypto_enabled,
        schema_initialized=report.schema_initialized,
        tables_present=report.tables_present,
        geo_units_count=report.geo_units_count,
        data_sources_count=report.data_sources_count,
        error=report.error,
    )

    foundation_ready = (
        report.connected
        and report.postgis_enabled
        and report.pgcrypto_enabled
        and report.schema_initialized
    )

    has_sources = (report.data_sources_count or 0) > 0
    has_geo_units = (report.geo_units_count or 0) > 0

    modules = [
        IntelligenceModuleStatus(
            key="data_integration",
            name="Data Integration",
            status="not_configured" if not has_sources else "awaiting_data",
            label="Not configured" if not has_sources else "Sources registered",
            detail=(
                "Connectors for NASA VIIRS, CEA, MoSPI, and Ports are scheduled for Milestone 2."
                if not has_sources
                else f"{report.data_sources_count} data source(s) registered."
            ),
            target_milestone="Milestone 2",
        ),
        IntelligenceModuleStatus(
            key="geospatial",
            name="Geospatial Boundaries",
            status="not_initialized" if not has_geo_units else "ready",
            label="Not seeded" if not has_geo_units else f"{report.geo_units_count} units loaded",
            detail=(
                "Tamil Nadu state/district boundary geometries will be loaded in Milestone 3."
                if not has_geo_units
                else "Administrative boundaries loaded in PostGIS."
            ),
            target_milestone="Milestone 3",
        ),
        IntelligenceModuleStatus(
            key="seai",
            name="Shadow Economic Activity Index (SEAI)",
            status="awaiting_data",
            label="Awaiting data",
            detail="Composite index engine activates once normalized regional signals are ingested.",
            target_milestone="Milestone 4",
        ),
        IntelligenceModuleStatus(
            key="nowcasting",
            name="GDP & GVA Nowcasting",
            status="not_available",
            label="Not available",
            detail="Statistical baselines and dynamic factor models will be trained in Milestone 5.",
            target_milestone="Milestone 5",
        ),
        IntelligenceModuleStatus(
            key="forecasting",
            name="Predictive Forecasting",
            status="not_initialized",
            label="Not initialized",
            detail="Horizon forecasting and uncertainty calibration begin in Milestone 5–6.",
            target_milestone="Milestone 5–6",
        ),
        IntelligenceModuleStatus(
            key="anomaly_detection",
            name="Anomaly Detection",
            status="not_initialized",
            label="Not initialized",
            detail="Change-point and Isolation Forest detectors activate in Milestone 6.",
            target_milestone="Milestone 6",
        ),
    ]

    setup_progress = [
        SetupProgressItem(
            key="backend_api",
            label="FastAPI service online",
            completed=True,
            detail=f"Running v{settings.app_version} ({settings.app_env}).",
        ),
        SetupProgressItem(
            key="postgres_connection",
            label="PostgreSQL connection established",
            completed=report.connected,
            detail=(
                f"Connected to '{report.database_name}' in {report.latency_ms} ms."
                if report.connected
                else (report.error or "Database container is not reachable.")
            ),
        ),
        SetupProgressItem(
            key="postgis_extension",
            label="PostGIS & pgcrypto extensions enabled",
            completed=report.postgis_enabled and report.pgcrypto_enabled,
            detail=(
                f"PostGIS {report.postgis_version} and pgcrypto active."
                if report.postgis_enabled and report.pgcrypto_enabled
                else "Waiting for PostgreSQL connection with PostGIS and pgcrypto extensions."
            ),
        ),
        SetupProgressItem(
            key="schema_migrations",
            label="Core schema tables migrated",
            completed=report.schema_initialized,
            detail=(
                f"{len(report.tables_present)}/6 core tables verified."
                if report.connected
                else "Run Alembic migrations once PostgreSQL is running."
            ),
        ),
        SetupProgressItem(
            key="data_sources_seed",
            label="Data source connectors configured",
            completed=has_sources,
            detail=(
                f"{report.data_sources_count} data source(s) configured."
                if has_sources
                else "Scheduled for Milestone 2 (Data Acquisition)."
            ),
        ),
    ]

    return SystemStatusResponse(
        project_name=settings.app_name,
        backend_status="online",
        environment=settings.app_env,
        version=settings.app_version,
        timestamp=datetime.now(timezone.utc),
        database=db_status,
        data_pipeline_status="not_configured" if not has_sources else "awaiting_data",
        data_pipeline_label="Not configured" if not has_sources else "Configured (idle)",
        initialization_status=(
            "foundation_ready" if foundation_ready else "foundation_incomplete"
        ),
        modules=modules,
        setup_progress=setup_progress,
        recent_events=list(_events_buffer),
    )


def build_system_components(settings: Settings) -> SystemComponentsResponse:
    """Return architectural component inventory for Milestone 1."""
    report = check_database_health()
    components = [
        ComponentMetadata(
            id="frontend-nextjs",
            name="Next.js Intelligence Terminal",
            layer="frontend",
            status="configured",
            description="App Router, TypeScript, Tailwind CSS, TanStack Query, MapLibre GL JS & Recharts ready.",
            milestone="Milestone 1",
        ),
        ComponentMetadata(
            id="backend-fastapi",
            name="FastAPI Core Service",
            layer="backend",
            status="online",
            description=f"Versioned REST API v1 running in {settings.app_env} mode.",
            milestone="Milestone 1",
        ),
        ComponentMetadata(
            id="db-postgis",
            name="PostgreSQL 16 + PostGIS 3.4",
            layer="database",
            status="connected" if report.connected else "disconnected",
            description="Spatial relational store for geo_units, observations, ingestion_runs, model_runs, and estimates.",
            milestone="Milestone 1",
        ),
        ComponentMetadata(
            id="data-engine",
            name="SHADOWGDP Data Engine",
            layer="data_engine",
            status="scaffolded",
            description="Source connectors, telemetry, preprocessing, and geospatial pipelines.",
            milestone="Milestone 2–3",
        ),
        ComponentMetadata(
            id="ml-engine",
            name="SHADOWGDP ML Engine",
            layer="ml_engine",
            status="scaffolded",
            description="SEAI construction, GDP/GVA nowcasting, forecasting, anomaly detection, and Bayesian uncertainty.",
            milestone="Milestone 4–6",
        ),
        ComponentMetadata(
            id="infra-docker",
            name="Docker Compose Infrastructure",
            layer="infrastructure",
            status="configured",
            description="Persistent PostGIS service with health checks and optional full-stack containers.",
            milestone="Milestone 1",
        ),
    ]
    return SystemComponentsResponse(
        project_name=settings.app_name,
        milestone="Milestone 1: Foundation",
        components=components,
        timestamp=datetime.now(timezone.utc),
    )
