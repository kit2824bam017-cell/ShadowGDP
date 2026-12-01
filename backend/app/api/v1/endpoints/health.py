from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.system import HealthResponse
from app.services.system_service import build_health_response

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
)
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service availability, version, environment, and server timestamp."""
    return build_health_response(settings)
