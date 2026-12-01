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
from data_engine.ingestion.official_stats.mospi.api_client import MospiApiClient
from data_engine.ingestion.official_stats.mospi.normalizer import MospiNormalizer
from data_engine.ingestion.official_stats.mospi.parser import MospiJsonParser
from data_engine.preprocessing.dates import month_bounds


class MospiConnector(BaseConnector):
    """MoSPI eSankhyiki official economic statistics connector (NAS GDP/GVA & IIP)."""

    source_code = "mospi"

    def __init__(
        self,
        settings=None,
        db=None,
        api_client: MospiApiClient | None = None,
    ) -> None:
        super().__init__(settings=settings, db=db)
        self.api_client = api_client or MospiApiClient(
            timeout_seconds=self.settings.ingestion_timeout_seconds,
            retry_limit=self.settings.ingestion_retry_limit,
            rate_limit_delay=self.settings.rate_limit_delay_seconds,
        )
        self.parser = MospiJsonParser()
        self.normalizer = MospiNormalizer(processing_version=self.settings.processing_version)

    def validate_configuration(self) -> None:
        if not self.settings.mospi_enabled:
            raise ConfigurationError("MoSPI connector is disabled by configuration.")

    def discover_available_data(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        dataset_code: str | None = None,
        limit: int | None = None,
    ) -> list[DiscoveredAsset]:
        assets: list[DiscoveredAsset] = []

        if not dataset_code or dataset_code == "nas_gdp_gva":
            # Discover recent Indian financial years for Quarterly GVA (code 1) and GDP (code 5)
            target_fys = ["2024-25", "2023-24"] if start_date or end_date else ["2024-25"]
            for fy in target_fys:
                for ind_code, label in ((1, "gva"), (5, "gdp")):
                    params = {
                        "series": "Current",
                        "frequency_code": 2,
                        "year": fy,
                        "indicator_code": ind_code,
                    }
                    assets.append(
                        DiscoveredAsset(
                            source_code=self.source_code,
                            dataset_code="nas_gdp_gva",
                            source_url=self.api_client.build_url(
                                self.api_client.NAS_ENDPOINT, params
                            ),
                            filename=f"mospi_nas_{label}_{fy}.json",
                            mime_type="application/json",
                            metadata={
                                "endpoint": self.api_client.NAS_ENDPOINT,
                                "params": params,
                            },
                        )
                    )

        if not dataset_code or dataset_code == "iip_monthly":
            ref_date = end_date or date(2025, 10, 1)
            p_start, p_end = month_bounds(ref_date.year, ref_date.month)
            params = {
                "base_year": "2011-12",
                "year": ref_date.year,
                "month_code": ref_date.month,
            }
            assets.append(
                DiscoveredAsset(
                    source_code=self.source_code,
                    dataset_code="iip_monthly",
                    source_url=self.api_client.build_url(
                        self.api_client.IIP_MONTHLY_ENDPOINT, params
                    ),
                    filename=f"mospi_iip_{ref_date.year}_{ref_date.month:02d}.json",
                    reference_period_start=p_start,
                    reference_period_end=p_end,
                    mime_type="application/json",
                    metadata={
                        "endpoint": self.api_client.IIP_MONTHLY_ENDPOINT,
                        "params": params,
                    },
                )
            )

        if limit is not None:
            return assets[:limit]
        return assets

    def fetch(self, asset: DiscoveredAsset) -> tuple[bytes, str | None]:
        meta = asset.metadata or {}
        endpoint = meta.get("endpoint")
        params = meta.get("params") or {}
        if not endpoint:
            raise ConfigurationError(f"Missing MoSPI endpoint metadata for {asset.filename}")
        raw_bytes = self.api_client.fetch_all_pages(endpoint, params)
        return raw_bytes, "application/json"

    def extract(
        self, raw_bytes: bytes, asset: RawAssetRecord
    ) -> list[dict[str, Any]]:
        return self.parser.parse(raw_bytes, asset)

    def normalize(
        self, extracted: list[dict[str, Any]], asset: RawAssetRecord
    ) -> list[NormalizedObservation]:
        return self.normalizer.normalize(extracted, asset)
