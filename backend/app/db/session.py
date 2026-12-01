from __future__ import annotations

import logging
import time
from collections.abc import Generator
from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Return the singleton SQLAlchemy engine configured from environment settings."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the singleton SQLAlchemy session factory."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session and ensuring cleanup."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def reset_engine() -> None:
    """Dispose the active engine (used during shutdown or test reconfiguration)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


@dataclass(slots=True)
class DatabaseHealthReport:
    """Live diagnostic snapshot of PostgreSQL, PostGIS, and schema availability."""

    connected: bool
    latency_ms: float | None
    database_name: str | None
    postgis_enabled: bool
    postgis_version: str | None
    pgcrypto_enabled: bool
    schema_initialized: bool
    tables_present: list[str]
    geo_units_count: int | None
    data_sources_count: int | None
    error: str | None = None


REQUIRED_TABLES = (
    "geo_units",
    "data_sources",
    "ingestion_runs",
    "observations",
    "model_runs",
    "estimates",
)


def check_database_health() -> DatabaseHealthReport:
    """Actively query PostgreSQL to verify connectivity, extensions, and schema state."""
    start = time.perf_counter()
    engine = get_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

            db_name = conn.execute(text("SELECT current_database()")).scalar_one_or_none()

            ext_rows = conn.execute(
                text(
                    "SELECT extname, extversion FROM pg_extension "
                    "WHERE extname IN ('postgis', 'pgcrypto')"
                )
            ).all()
            extensions = {row[0]: row[1] for row in ext_rows}

            tables_present: list[str] = []
            for table_name in REQUIRED_TABLES:
                exists = conn.execute(
                    text("SELECT to_regclass(:table_ref)"),
                    {"table_ref": f"public.{table_name}"},
                ).scalar_one_or_none()
                if exists is not None:
                    tables_present.append(table_name)

            schema_initialized = len(tables_present) == len(REQUIRED_TABLES)
            geo_units_count: int | None = None
            data_sources_count: int | None = None
            if "geo_units" in tables_present:
                geo_units_count = int(
                    conn.execute(text("SELECT COUNT(*) FROM geo_units")).scalar_one()
                )
            if "data_sources" in tables_present:
                data_sources_count = int(
                    conn.execute(text("SELECT COUNT(*) FROM data_sources")).scalar_one()
                )

            return DatabaseHealthReport(
                connected=True,
                latency_ms=latency_ms,
                database_name=db_name,
                postgis_enabled="postgis" in extensions,
                postgis_version=extensions.get("postgis"),
                pgcrypto_enabled="pgcrypto" in extensions,
                schema_initialized=schema_initialized,
                tables_present=tables_present,
                geo_units_count=geo_units_count,
                data_sources_count=data_sources_count,
            )
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed: %s", exc)
        return DatabaseHealthReport(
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
            error=str(exc.__class__.__name__) + ": " + str(exc).splitlines()[0],
        )
