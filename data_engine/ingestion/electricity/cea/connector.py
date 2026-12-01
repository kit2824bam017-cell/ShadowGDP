from __future__ import annotations

from datetime import date
from typing import Any

from data_engine.core.contracts import (
    DiscoveredAsset,
    NormalizedObservation,
    RawAssetRecord,
)
from data_engine.core.exceptions import ConfigurationError
from data_engine.ingestion.base.connector import BaseConnector
from data_engine.ingestion.base.downloader import SafeHttpDownloader
from data_engine.ingestion.electricity.cea.discovery import CeaReportDiscovery
from data_engine.ingestion.electricity.cea.normalizer import CeaNormalizer
from data_engine.ingestion.electricity.cea.parser import CeaExcelParser


class CeaConnector(BaseConnector):
    """Central Electricity Authority / National Power Portal connector."""

    source_code = "cea"

    def __init__(self, settings=None, db=None, downloader: SafeHttpDownloader | None = None) -> None:
        super().__init__(settings=settings, db=db)
        self.downloader = downloader or SafeHttpDownloader(
            timeout_seconds=self.settings.ingestion_timeout_seconds,
            retry_limit=self.settings.ingestion_retry_limit,
            max_bytes=self.settings.max_download_bytes,
            rate_limit_delay=self.settings.rate_limit_delay_seconds,
        )
        self.discovery = CeaReportDiscovery(downloader=self.downloader)
        self.parser = CeaExcelParser()
        self.normalizer = CeaNormalizer(processing_version=self.settings.processing_version)

    def validate_configuration(self) -> None:
        if not self.settings.cea_enabled:
            raise ConfigurationError("CEA connector is disabled by configuration.")

    def discover_available_data(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        dataset_code: str | None = None,
        limit: int | None = None,
    ) -> list[DiscoveredAsset]:
        return self.discovery.discover(
            start_date=start_date,
            end_date=end_date,
            dataset_code=dataset_code,
            limit=limit,
        )

    def fetch(self, asset: DiscoveredAsset) -> tuple[bytes, str | None]:
        resp = self.downloader.fetch_bytes(
            asset.source_url,
            allowed_mime_prefixes=(
                "application/vnd.ms-excel",
                "application/vnd.openxmlformats-officedocument",
                "application/octet-stream",
            ),
        )
        return resp.content, resp.mime_type

    def extract(
        self, raw_bytes: bytes, asset: RawAssetRecord
    ) -> list[dict[str, Any]]:
        return self.parser.parse(raw_bytes, asset)

    def normalize(
        self, extracted: list[dict[str, Any]], asset: RawAssetRecord
    ) -> list[NormalizedObservation]:
        return self.normalizer.normalize(extracted, asset)
