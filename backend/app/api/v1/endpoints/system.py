from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.system import SystemComponentsResponse, SystemStatusResponse
from app.services.system_service import build_system_components, build_system_status

router = APIRouter(prefix="/system", tags=["System"])


@router.get(
    "/status",
    response_model=SystemStatusResponse,
    summary="Live platform and database status",
)
def get_system_status(
    settings: Settings = Depends(get_settings),
) -> SystemStatusResponse:
    """Return live backend, PostgreSQL/PostGIS, module readiness, and runtime events."""
    return build_system_status(settings)


@router.get(
    "/components",
    response_model=SystemComponentsResponse,
    summary="Architectural component inventory",
)
def get_system_components(
    settings: Settings = Depends(get_settings),
) -> SystemComponentsResponse:
    """Return the inventory and Milestone 1 readiness of SHADOWGDP subsystems."""
    return build_system_components(settings)
