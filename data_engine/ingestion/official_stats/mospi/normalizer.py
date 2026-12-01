from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from data_engine.core.contracts import NormalizedObservation, RawAssetRecord
from data_engine.ingestion.base.normalizer import BaseNormalizer
from data_engine.preprocessing.cleaning import clean_label, parse_numeric
from data_engine.preprocessing.dates import (
    indian_fy_quarter_bounds,
    parse_indian_financial_year,
    parse_month_year_text,
)
from data_engine.preprocessing.units import normalize_unit


class MospiNormalizer(BaseNormalizer):
    """Normalizes MoSPI NAS (GDP/GVA) and IIP records while preserving base year and price basis."""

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
            ds_code = str(row.get("_dataset_code") or asset.dataset_code)
            if ds_code == "nas_gdp_gva":
                observations.extend(self._normalize_nas_row(row, asset, now))
            elif ds_code == "iip_monthly":
                observations.extend(self._normalize_iip_row(row, asset, now))

        return observations

    def _normalize_nas_row(
        self, row: dict[str, Any], asset: RawAssetRecord, now: datetime
    ) -> list[NormalizedObservation]:
        fy_text = str(row.get("year") or "").strip()
        if not fy_text:
            return []

        freq = str(row.get("frequency") or "Annual").strip().lower()
        quarter = row.get("quarter")
        try:
            if freq == "quarterly" and quarter:
                p_start, p_end = indian_fy_quarter_bounds(fy_text, str(quarter))
                period_freq = "quarterly"
            else:
                p_start, p_end = parse_indian_financial_year(fy_text)
                period_freq = "annual"
        except ValueError:
            return []

        base_year = clean_label(row.get("base_year") or "unknown")
        series = clean_label(row.get("series") or "Current")
        indicator = clean_label(row.get("indicator") or "GDP/GVA")
        industry = clean_label(row.get("industry") or "Total")
        subindustry = clean_label(row.get("subindustry") or "")
        inst_sector = clean_label(row.get("institutional_sector") or "")
        revision = clean_label(row.get("revision") or "initial")
        raw_unit = clean_label(row.get("unit") or "₹ Crore")

        metric_slug = (
            "mospi_nas_gdp"
            if "domestic product" in indicator.lower()
            else "mospi_nas_gva"
            if "value added" in indicator.lower()
            else f"mospi_nas_{indicator.lower().replace(' ', '_')[:48]}"
        )

        out: list[NormalizedObservation] = []
        for price_basis, field_name in (("constant", "constant_price"), ("current", "current_price")):
            val = parse_numeric(row.get(field_name))
            if val is None:
                continue
            conv = normalize_unit(val, raw_unit)
            dim_parts = [
                f"base={base_year}",
                f"series={series}",
                f"price={price_basis}",
                f"ind={industry[:60]}",
            ]
            if subindustry:
                dim_parts.append(f"sub={subindustry[:40]}")
            if inst_sector:
                dim_parts.append(f"sec={inst_sector[:30]}")
            dim_key = "|".join(dim_parts)

            out.append(
                NormalizedObservation(
                    source_code="mospi",
                    dataset_code=asset.dataset_code,
                    geo_code="IND",
                    geo_name="India",
                    geo_type="country",
                    metric=f"{metric_slug}_{price_basis}",
                    original_metric=f"{indicator} ({price_basis} price)",
                    period_start=p_start,
                    period_end=p_end,
                    period_frequency=period_freq,
                    value=conv.value,
                    original_value=conv.original_value,
                    unit=conv.unit,
                    original_unit=conv.original_unit,
                    retrieved_at=asset.retrieved_at,
                    processed_at=now,
                    vintage=f"base_{base_year}_{revision}",
                    revision_status=revision.lower() if revision else "initial",
                    source_reference=asset.source_url,
                    raw_asset_id=asset.snapshot_id,
                    processing_version=self.processing_version,
                    is_derived=False,
                    dimension_key=dim_key[:250],
                    metadata={
                        "base_year": base_year,
                        "series": series,
                        "price_basis": price_basis,
                        "financial_year": fy_text,
                        "quarter": quarter,
                        "industry": industry,
                        "subindustry": subindustry or None,
                        "institutional_sector": inst_sector or None,
                        "revision": revision,
                    },
                )
            )
        return out

    def _normalize_iip_row(
        self, row: dict[str, Any], asset: RawAssetRecord, now: datetime
    ) -> list[NormalizedObservation]:
        year = row.get("year")
        month_name = clean_label(row.get("month") or "")
        if not year or not month_name:
            return []
        bounds = parse_month_year_text(f"{month_name} {year}")
        if bounds is None:
            return []
        p_start, p_end = bounds

        base_year = clean_label(row.get("base_year") or "2011-12")
        iip_type = clean_label(row.get("type") or "General")
        category = clean_label(row.get("category") or "General")
        sub_category = clean_label(row.get("sub_category") or "")

        out: list[NormalizedObservation] = []
        idx_val = parse_numeric(row.get("index"))
        if idx_val is not None:
            dim_key = f"base={base_year}|type={iip_type}|cat={category[:60]}|sub={sub_category[:60]}"
            out.append(
                NormalizedObservation(
                    source_code="mospi",
                    dataset_code=asset.dataset_code,
                    geo_code="IND",
                    geo_name="India",
                    geo_type="country",
                    metric="iip_index",
                    original_metric=f"IIP {iip_type} - {category} {sub_category}".strip(),
                    period_start=p_start,
                    period_end=p_end,
                    period_frequency="monthly",
                    value=idx_val,
                    original_value=idx_val,
                    unit="Index",
                    original_unit="Index",
                    retrieved_at=asset.retrieved_at,
                    processed_at=now,
                    vintage=f"base_{base_year}",
                    revision_status="initial",
                    source_reference=asset.source_url,
                    raw_asset_id=asset.snapshot_id,
                    processing_version=self.processing_version,
                    is_derived=False,
                    dimension_key=dim_key[:250],
                    metadata={
                        "base_year": base_year,
                        "iip_type": iip_type,
                        "category": category,
                        "sub_category": sub_category or None,
                        "growth_rate_reported": parse_numeric(row.get("growth_rate")),
                    },
                )
            )
        return out
