from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = DATA_ENGINE_DIR.parent


class DataEngineSettings(BaseSettings):
    """Configuration for SHADOWGDP data acquisition and ingestion pipelines."""

    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(REPO_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    database_url_override: str | None = Field(default=None, alias="DATABASE_URL")
    postgres_db: str = Field(default="shadowgdp")
    postgres_user: str = Field(default="shadowadmin")
    postgres_password: str = Field(default="change_me_local_dev_password")
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5432, ge=1, le=65535)

    data_storage_root: str = Field(default=str(REPO_ROOT / "storage"))
    processing_version: str = Field(default="0.2.0")

    # NASA VIIRS / Google Earth Engine
    viirs_enabled: bool = Field(default=True)
    earth_engine_project: str | None = Field(default=None)
    viirs_start_date: str = Field(default="2026-10-01")
    viirs_end_date: str = Field(default="2026-10-31")
    viirs_export_bucket: str | None = Field(default=None)
    viirs_scale: int = Field(default=500, ge=100, le=5000)

    # Connector feature toggles
    cea_enabled: bool = Field(default=True)
    mospi_enabled: bool = Field(default=True)
    ports_enabled: bool = Field(default=True)

    # HTTP & pipeline execution controls
    ingestion_concurrency: int = Field(default=2, ge=1, le=16)
    ingestion_retry_limit: int = Field(default=3, ge=1, le=10)
    ingestion_timeout_seconds: int = Field(default=60, ge=5, le=600)
    max_download_bytes: int = Field(default=100 * 1024 * 1024, ge=1024)
    rate_limit_delay_seconds: float = Field(default=0.5, ge=0.0, le=30.0)

    # Scheduler
    scheduler_enabled: bool = Field(default=False)
    scheduler_timezone: str = Field(default="Asia/Kolkata")

    @computed_field
    @property
    def storage_root_path(self) -> Path:
        return Path(self.data_storage_root).resolve()

    @computed_field
    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override
        from urllib.parse import quote_plus

        user = quote_plus(self.postgres_user)
        password = quote_plus(self.postgres_password)
        return (
            f"postgresql+psycopg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache(maxsize=1)
def get_data_engine_settings() -> DataEngineSettings:
    """Return cached data engine settings."""
    return DataEngineSettings()
