from fastapi import APIRouter

from app.api.v1.endpoints import (
    data_quality,
    data_sources,
    features,
    geography,
    geospatial,
    health,
    ingestion,
    observations,
    regions,
    system,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(system.router)
api_v1_router.include_router(regions.router)
api_v1_router.include_router(data_sources.router)
api_v1_router.include_router(ingestion.router)
api_v1_router.include_router(observations.router)
api_v1_router.include_router(data_quality.router)
api_v1_router.include_router(geography.router)
api_v1_router.include_router(geospatial.router)
api_v1_router.include_router(features.router)
