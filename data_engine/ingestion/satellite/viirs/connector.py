from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from data_engine.core.contracts import (
    DiscoveredAsset,
    NormalizedObservation,
    RawAssetRecord,
)
from data_engine.core.exceptions import AuthenticationError, ParsingError
from data_engine.ingestion.base.connector import BaseConnector
from data_engine.ingestion.satellite.viirs.aggregation import (
    DailyViirsSummary,
    aggregate_daily_to_monthly,
)
from data_engine.ingestion.satellite.viirs.config import ViirsConfig
from data_engine.ingestion.satellite.viirs.earth_engine import (
    EarthEngineViirsClient,
    check_earth_engine_credentials,
)
from data_engine.preprocessing.dates import parse_flexible_date


class ViirsConnector(BaseConnector):
    """NASA VIIRS VNP46A2 Nighttime Lights connector via Google Earth Engine."""

    source_code = "nasa_viirs"

    def __init__(self, settings=None, db=None, ee_client: EarthEngineViirsClient | None = None) -> None:
        super().__init__(settings=settings, db=db)
        self.config = ViirsConfig(scale_meters=self.settings.viirs_scale)
        self.ee_client = ee_client or EarthEngineViirsClient(
            project_id=self.settings.earth_engine_project,
            config=self.config,
        )

    def validate_configuration(self) -> None:
        if not self.settings.viirs_enabled:
            raise AuthenticationError("NASA VIIRS connector is disabled by configuration.")
        ok, message = check_earth_engine_credentials(self.settings.earth_engine_project)
        if not ok:
            raise AuthenticationError(message)

    def discover_available_data(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        dataset_code: str | None = None,
        limit: int | None = None,
    ) -> list[DiscoveredAsset]:
        s_date = start_date or parse_flexible_date(self.settings.viirs_start_date) or date(2026, 10, 1)
        e_date = end_date or parse_flexible_date(self.settings.viirs_end_date) or date(2026, 10, 31)
        ds_code = dataset_code or "vnp46a2_ntl"
        filename = f"vnp46a2_TN_{s_date.isoformat()}_{e_date.isoformat()}.json"

        return [
            DiscoveredAsset(
                source_code=self.source_code,
                dataset_code=ds_code,
                source_url=f"earthengine://{self.config.collection_id}",
                filename=filename,
                reference_period_start=s_date,
                reference_period_end=e_date,
                mime_type="application/json",
                metadata={
                    "scale_meters": self.config.scale_meters,
                    "region_code": self.config.target_region_code,
                },
            )
        ]

    def fetch(self, asset: DiscoveredAsset) -> tuple[bytes, str | None]:
        s_date = asset.reference_period_start or date(2026, 10, 1)
        e_date = asset.reference_period_end or date(2026, 10, 31)
        raw_bytes = self.ee_client.fetch_daily_tamil_nadu_summaries(s_date, e_date)
        return raw_bytes, "application/json"

    def extract(
        self, raw_bytes: bytes, asset: RawAssetRecord
    ) -> list[dict[str, Any]]:
        try:
            payload = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise ParsingError(f"Invalid VIIRS JSON payload: {exc}") from exc

        features = payload.get("features")
        if not isinstance(features, list):
            raise ParsingError("Missing 'features' list in VIIRS payload.")

        records: list[dict[str, Any]] = []
        for feat in features:
            props = feat.get("properties", {}) if isinstance(feat, dict) else {}
            if props.get("date"):
                records.append(props)
        return records

    def normalize(
        self, extracted: list[dict[str, Any]], asset: RawAssetRecord
    ) -> list[NormalizedObservation]:
        daily_summaries: list[DailyViirsSummary] = []
        observations: list[NormalizedObservation] = []
        now = datetime.now(timezone.utc)

        for row in extracted:
            obs_date = parse_flexible_date(str(row.get("date", "")))
            if obs_date is None:
                continue

            summary = DailyViirsSummary(
                observation_date=obs_date,
                geo_code=self.config.target_region_code,
                geo_name=self.config.target_region_name,
                geo_type="state",
                direct_mean_radiance=row.get("direct_mean"),
                gap_filled_mean_radiance=row.get("gap_filled_mean"),
                direct_median_radiance=row.get("direct_median"),
                gap_filled_median_radiance=row.get("gap_filled_median"),
                direct_p90_radiance=row.get("direct_p90"),
                valid_pixel_count=int(row.get("valid_pixel_count") or 0),
                high_quality_pixel_count=int(row.get("high_quality_pixel_count") or 0),
                total_pixel_count=int(row.get("total_pixel_count") or 0),
            )
            daily_summaries.append(summary)

            # Daily quality-controlled direct observation
            if summary.direct_mean_radiance is not None:
                observations.append(
                    NormalizedObservation(
                        source_code=self.source_code,
                        dataset_code=asset.dataset_code,
                        geo_code=summary.geo_code,
                        geo_name=summary.geo_name,
                        geo_type=summary.geo_type,
                        metric="ntl_mean_radiance",
                        original_metric="DNB_BRDF_Corrected_NTL_mean",
                        period_start=obs_date,
                        period_end=obs_date,
                        period_frequency="daily",
                        value=float(summary.direct_mean_radiance),
                        original_value=float(summary.direct_mean_radiance),
                        unit="nW/cm2/sr",
                        original_unit="nW/cm2/sr",
                        retrieved_at=asset.retrieved_at,
                        processed_at=now,
                        source_reference=asset.source_url,
                        raw_asset_id=asset.snapshot_id,
                        processing_version=self.settings.processing_version,
                        is_derived=False,
                        dimension_key="band=direct_brdf",
                        metadata={
                            "band": "DNB_BRDF_Corrected_NTL",
                            "pixel_coverage_pct": summary.high_quality_coverage_pct,
                            "valid_pixel_count": summary.high_quality_pixel_count,
                            "total_pixel_count": summary.total_pixel_count,
                            "system_index": row.get("system_index"),
                        },
                    )
                )

            # Daily gap-filled observation stored distinctly
            if summary.gap_filled_mean_radiance is not None:
                observations.append(
                    NormalizedObservation(
                        source_code=self.source_code,
                        dataset_code=asset.dataset_code,
                        geo_code=summary.geo_code,
                        geo_name=summary.geo_name,
                        geo_type=summary.geo_type,
                        metric="ntl_mean_radiance",
                        original_metric="Gap_Filled_DNB_BRDF_Corrected_NTL_mean",
                        period_start=obs_date,
                        period_end=obs_date,
                        period_frequency="daily",
                        value=float(summary.gap_filled_mean_radiance),
                        original_value=float(summary.gap_filled_mean_radiance),
                        unit="nW/cm2/sr",
                        original_unit="nW/cm2/sr",
                        retrieved_at=asset.retrieved_at,
                        processed_at=now,
                        source_reference=asset.source_url,
                        raw_asset_id=asset.snapshot_id,
                        processing_version=self.settings.processing_version,
                        is_derived=False,
                        dimension_key="band=gap_filled_brdf",
                        metadata={
                            "band": "Gap_Filled_DNB_BRDF_Corrected_NTL",
                            "pixel_coverage_pct": summary.pixel_coverage_pct,
                            "valid_pixel_count": summary.valid_pixel_count,
                            "total_pixel_count": summary.total_pixel_count,
                        },
                    )
                )

        # Monthly derived aggregates (explicitly flagged is_derived=True)
        for monthly in aggregate_daily_to_monthly(daily_summaries):
            if monthly["direct_mean_radiance"] is not None:
                observations.append(
                    NormalizedObservation(
                        source_code=self.source_code,
                        dataset_code=asset.dataset_code,
                        geo_code=monthly["geo_code"],
                        geo_name=monthly["geo_name"],
                        geo_type=monthly["geo_type"],
                        metric="ntl_mean_radiance",
                        original_metric="Monthly_Mean_DNB_BRDF_Corrected_NTL",
                        period_start=monthly["period_start"],
                        period_end=monthly["period_end"],
                        period_frequency="monthly",
                        value=monthly["direct_mean_radiance"],
                        original_value=monthly["direct_mean_radiance"],
                        unit="nW/cm2/sr",
                        original_unit="nW/cm2/sr",
                        retrieved_at=asset.retrieved_at,
                        processed_at=now,
                        source_reference=asset.source_url,
                        raw_asset_id=asset.snapshot_id,
                        processing_version=self.settings.processing_version,
                        is_derived=True,
                        dimension_key="band=direct_brdf|agg=monthly_mean",
                        metadata={
                            "band": "DNB_BRDF_Corrected_NTL",
                            "valid_observation_count": monthly["valid_observation_count"],
                            "total_days_observed": monthly["total_days_observed"],
                            "valid_pixel_count": monthly["valid_pixel_count"],
                            "pixel_coverage_pct": monthly["high_quality_coverage_pct"],
                        },
                    )
                )
            if monthly["direct_median_radiance"] is not None:
                observations.append(
                    NormalizedObservation(
                        source_code=self.source_code,
                        dataset_code=asset.dataset_code,
                        geo_code=monthly["geo_code"],
                        geo_name=monthly["geo_name"],
                        geo_type=monthly["geo_type"],
                        metric="ntl_median_radiance",
                        original_metric="Monthly_Median_DNB_BRDF_Corrected_NTL",
                        period_start=monthly["period_start"],
                        period_end=monthly["period_end"],
                        period_frequency="monthly",
                        value=monthly["direct_median_radiance"],
                        original_value=monthly["direct_median_radiance"],
                        unit="nW/cm2/sr",
                        original_unit="nW/cm2/sr",
                        retrieved_at=asset.retrieved_at,
                        processed_at=now,
                        source_reference=asset.source_url,
                        raw_asset_id=asset.snapshot_id,
                        processing_version=self.settings.processing_version,
                        is_derived=True,
                        dimension_key="band=direct_brdf|agg=monthly_median",
                        metadata={
                            "band": "DNB_BRDF_Corrected_NTL",
                            "valid_observation_count": monthly["valid_observation_count"],
                            "pixel_coverage_pct": monthly["high_quality_coverage_pct"],
                        },
                    )
                )

        return observations
