from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import check_database_health, reset_engine
from app.schemas.errors import ErrorDetail, ErrorResponse
from app.services.system_service import record_system_event

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info(
        "Starting %s backend v%s in %s environment",
        settings.app_name,
        settings.app_version,
        settings.app_env,
    )
    record_system_event(
        level="info",
        source="backend",
        message=f"{settings.app_name} API v{settings.app_version} started ({settings.app_env}).",
    )
    report = check_database_health()
    if report.connected:
        logger.info(
            "Database check succeeded (%s, PostGIS=%s)",
            report.database_name,
            report.postgis_version or "missing",
        )
    else:
        logger.warning("Database unavailable at startup: %s", report.error)

    try:
        yield
    finally:
        logger.info("Shutting down %s backend", settings.app_name)
        reset_engine()


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=f"{settings.app_name} API",
        description=(
            "AI-Powered Alternative Economic Intelligence Platform — "
            "Milestone 1 Foundation API"
        ),
        version=settings.app_version,
        openapi_url="/api/v1/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        payload = ErrorResponse(
            error=ErrorDetail(
                code=f"http_{exc.status_code}",
                message=str(exc.detail),
            ),
            timestamp=datetime.now(timezone.utc),
            path=request.url.path,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(mode="json"),
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        payload = ErrorResponse(
            error=ErrorDetail(
                code="validation_error",
                message="Request validation failed.",
                details=exc.errors(),
            ),
            timestamp=datetime.now(timezone.utc),
            path=request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=payload.model_dump(mode="json"),
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error while serving %s", request.url.path, exc_info=exc)
        payload = ErrorResponse(
            error=ErrorDetail(
                code="internal_server_error",
                message="An unexpected internal error occurred.",
            ),
            timestamp=datetime.now(timezone.utc),
            path=request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(mode="json"),
        )

    application.include_router(api_v1_router, prefix="/api/v1")
    return application


app = create_application()
