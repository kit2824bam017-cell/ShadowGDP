from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from data_engine.core.contracts import NormalizedObservation, RawAssetRecord
from data_engine.ingestion.base.normalizer import BaseNormalizer
from data_engine.preprocessing.dates import parse_flexible_date
from data_engine.preprocessing.geography import resolve_geography
from data_engine.preprocessing.units import normalize_unit


class PortsNormalizer(BaseNormalizer):
    """Normalizes port-wise and commodity-wise maritime cargo records."""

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
            p_start = parse_flexible_date(str(row.get("period_start") or ""))
            p_end = parse_flexible_date(str(row.get("period_end") or ""))
            if p_start is None or p_end is None:
                continue

            table_kind = row.get("table_kind")
            raw_unit = str(row.get("unit") or "Tonnes")
            raw_val = float(row["value"])
            conv = normalize_unit(raw_val, raw_unit)
            rev_status = str(row.get("revision_status") or "advance")

            if table_kind == "port_wise":
                port_label = str(row.get("port_name") or "")
                geo = resolve_geography(port_label)
                geo_code = geo.geo_code if geo else "UNRESOLVED"
                geo_name = geo.geo_name if geo else port_label
                geo_type = geo.geo_type if geo else "major_port"
                traffic = str(row.get("traffic_type") or "Total")

                observations.append(
                    NormalizedObservation(
                        source_code="ports",
                        dataset_code=asset.dataset_code,
                        geo_code=geo_code,
                        geo_name=geo_name,
                        geo_type=geo_type,
                        metric="port_cargo_handled",
                        original_metric=f"Cargo Handled ({traffic}) ({raw_unit})",
                        period_start=p_start,
                        period_end=p_end,
                        period_frequency="monthly",
                        value=conv.value,
                        original_value=conv.original_value,
                        unit=conv.unit,
                        original_unit=conv.original_unit,
                        retrieved_at=asset.retrieved_at,
                        processed_at=now,
                        vintage=rev_status,
                        revision_status=rev_status,
                        source_reference=asset.source_url,
                        raw_asset_id=asset.snapshot_id,
                        processing_version=self.processing_version,
                        is_derived=False,
                        dimension_key=f"traffic={traffic}|port={port_label[:60]}",
                        metadata={
                            "table_kind": "port_wise",
                            "raw_port_name": port_label,
                            "traffic_type": traffic,
                            "yoy_pct_reported": row.get("yoy_pct"),
                            "page": row.get("page"),
                        },
                    )
                )

            elif table_kind == "commodity_wise":
                commodity = str(row.get("commodity") or "Unknown")
                group = str(row.get("principal_group") or "General")
                observations.append(
                    NormalizedObservation(
                        source_code="ports",
                        dataset_code=asset.dataset_code,
                        geo_code="IND-MAJOR-PORTS",
                        geo_name="All Major Ports (India)",
                        geo_type="port_aggregate",
                        metric="commodity_cargo_handled",
                        original_metric=f"Commodity Cargo - {commodity} ({raw_unit})",
                        period_start=p_start,
                        period_end=p_end,
                        period_frequency="monthly",
                        value=conv.value,
                        original_value=conv.original_value,
                        unit=conv.unit,
                        original_unit=conv.original_unit,
                        retrieved_at=asset.retrieved_at,
                        processed_at=now,
                        vintage=rev_status,
                        revision_status=rev_status,
                        source_reference=asset.source_url,
                        raw_asset_id=asset.snapshot_id,
                        processing_version=self.processing_version,
                        is_derived=False,
                        dimension_key=f"group={group[:50]}|commodity={commodity[:80]}",
                        metadata={
                            "table_kind": "commodity_wise",
                            "principal_group": group,
                            "commodity": commodity,
                            "page": row.get("page"),
                        },
                    )
                )

        return observations
