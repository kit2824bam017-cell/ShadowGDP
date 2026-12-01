from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response schema for `/api/v1/health`."""

    project_name: str
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    timestamp: datetime


class DatabaseStatus(BaseModel):
    """Live database connectivity and PostGIS extension diagnostics."""

    status: Literal["connected", "disconnected"]
    connected: bool
    latency_ms: float | None = None
    database_name: str | None = None
    postgis_enabled: bool = False
    postgis_version: str | None = None
    pgcrypto_enabled: bool = False
    schema_initialized: bool = False
    tables_present: list[str] = Field(default_factory=list)
    geo_units_count: int | None = None
    data_sources_count: int | None = None
    error: str | None = None


class IntelligenceModuleStatus(BaseModel):
    """Operational readiness state of an analytical or pipeline module."""

    key: str
    name: str
    status: Literal[
        "not_configured",
        "awaiting_data",
        "not_available",
        "not_initialized",
        "ready",
    ]
    label: str
    detail: str
    target_milestone: str


class SetupProgressItem(BaseModel):
    """Verification checklist item for Milestone 1 foundation readiness."""

    key: str
    label: str
    completed: bool
    detail: str


class SystemEvent(BaseModel):
    """Runtime event recorded by the backend process."""

    id: str
    timestamp: datetime
    level: Literal["info", "warning", "error"]
    source: str
    message: str


class SystemStatusResponse(BaseModel):
    """Response schema for `/api/v1/system/status`."""

    project_name: str
    backend_status: Literal["online"]
    environment: str
    version: str
    timestamp: datetime
    database: DatabaseStatus
    data_pipeline_status: Literal["not_configured", "awaiting_data", "active"]
    data_pipeline_label: str
    initialization_status: Literal["foundation_incomplete", "foundation_ready"]
    modules: list[IntelligenceModuleStatus]
    setup_progress: list[SetupProgressItem]
    recent_events: list[SystemEvent]


class ComponentMetadata(BaseModel):
    """Architectural component descriptor returned by `/api/v1/system/components`."""

    id: str
    name: str
    layer: Literal["frontend", "backend", "database", "data_engine", "ml_engine", "infrastructure"]
    status: str
    description: str
    milestone: str


class SystemComponentsResponse(BaseModel):
    """Response schema for `/api/v1/system/components`."""

    project_name: str
    milestone: str
    components: list[ComponentMetadata]
    timestamp: datetime
