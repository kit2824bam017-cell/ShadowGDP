from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from data_engine.core.contracts import NormalizedObservation, RawAssetRecord
from data_engine.ingestion.base.normalizer import BaseNormalizer
from data_engine.preprocessing.dates import parse_flexible_date
from data_engine.preprocessing.geography import resolve_geography
from data_engine.preprocessing.units import normalize_unit


class CeaNormalizer(BaseNormalizer):
    """Normalizes parsed CEA/NPP electricity generation records."""

    def __init__(self, processing_version: str = "0.2.0") -> None:
        self.processing_version = processing_version

    def normalize(
        self,
        records: list[dict[str, Any]],
        asset: RawAssetRecord,
    ) -> list[NormalizedObservation]:
        observations: list[NormalizedObservation] = []
        now = datetime.now(timezone.utc)

        for row in records:
            geo = resolve_geography(str(row.get("geo_label", "")))
            geo_code = geo.geo_code if geo else "UNRESOLVED"
            geo_name = geo.geo_name if geo else str(row.get("geo_label", "Unknown"))
            geo_type = geo.geo_type if geo else str(row.get("geo_level", "unknown"))

            sector = str(row.get("sector", "ALL"))
            fuel = str(row.get("fuel_type", "ALL"))
            dim_key = f"sector={sector}|fuel={fuel}"

            report_kind = row.get("report_kind")
            if report_kind in {"dgr1", "dgr2"}:
                obs_date = parse_flexible_date(str(row.get("report_date", "")))
                if obs_date is None:
                    continue

                if row.get("daily_actual_mu") is not None:
                    conv = normalize_unit(float(row["daily_actual_mu"]), "MU")
                    observations.append(
                        NormalizedObservation(
                            source_code="cea",
                            dataset_code=asset.dataset_code,
                            geo_code=geo_code,
                            geo_name=geo_name,
                            geo_type=geo_type,
                            metric="electricity_generation_daily",
                            original_metric="Today's Actual Generation (MU)",
                            period_start=obs_date,
                            period_end=obs_date,
                            period_frequency="daily",
                            value=conv.value,
                            original_value=conv.original_value,
                            unit=conv.unit,
                            original_unit=conv.original_unit,
                            retrieved_at=asset.retrieved_at,
                            processed_at=now,
                            source_reference=asset.source_url,
                            raw_asset_id=asset.snapshot_id,
                            processing_version=self.processing_version,
                            is_derived=False,
                            dimension_key=dim_key,
                            metadata={
                                "report_kind": report_kind,
                                "sector": sector,
                                "fuel_type": fuel,
                                "raw_geo_label": row.get("geo_label"),
                                "row_index": row.get("row_index"),
                            },
                        )
                    )

                if row.get("monitored_capacity_mw") is not None and sector == "ALL" and fuel == "ALL":
                    conv_cap = normalize_unit(float(row["monitored_capacity_mw"]), "MW")
                    observations.append(
                        NormalizedObservation(
                            source_code="cea",
                            dataset_code=asset.dataset_code,
                            geo_code=geo_code,
                            geo_name=geo_name,
                            geo_type=geo_type,
                            metric="electricity_monitored_capacity",
                            original_metric="Monitored Capacity (MW)",
                            period_start=obs_date,
                            period_end=obs_date,
                            period_frequency="daily",
                            value=conv_cap.value,
                            original_value=conv_cap.original_value,
                            unit=conv_cap.unit,
                            original_unit=conv_cap.original_unit,
                            retrieved_at=asset.retrieved_at,
                            processed_at=now,
                            source_reference=asset.source_url,
                            raw_asset_id=asset.snapshot_id,
                            processing_version=self.processing_version,
                            is_derived=False,
                            dimension_key=dim_key,
                            metadata={
                                "report_kind": report_kind,
                                "raw_geo_label": row.get("geo_label"),
                            },
                        )
                    )

            elif report_kind == "18_col_act-1":
                p_start = parse_flexible_date(str(row.get("period_start", "")))
                p_end = parse_flexible_date(str(row.get("period_end", "")))
                if p_start is None or p_end is None:
                    continue
                if row.get("monthly_actual_gwh") is not None:
                    conv_m = normalize_unit(float(row["monthly_actual_gwh"]), "GWh")
                    observations.append(
                        NormalizedObservation(
                            source_code="cea",
                            dataset_code=asset.dataset_code,
                            geo_code=geo_code,
                            geo_name=geo_name,
                            geo_type=geo_type,
                            metric="electricity_generation_monthly",
                            original_metric="Monthly Generation Actual (GWh)",
                            period_start=p_start,
                            period_end=p_end,
                            period_frequency="monthly",
                            value=conv_m.value,
                            original_value=conv_m.original_value,
                            unit=conv_m.unit,
                            original_unit=conv_m.original_unit,
                            retrieved_at=asset.retrieved_at,
                            processed_at=now,
                            source_reference=asset.source_url,
                            raw_asset_id=asset.snapshot_id,
                            processing_version=self.processing_version,
                            is_derived=False,
                            dimension_key=f"fuel={fuel}",
                            metadata={
                                "report_kind": report_kind,
                                "fuel_type": fuel,
                            },
                        )
                    )

        return observations
