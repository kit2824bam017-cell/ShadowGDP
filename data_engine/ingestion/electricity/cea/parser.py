from __future__ import annotations

import io
import re
from typing import Any

import pandas as pd

from data_engine.core.contracts import RawAssetRecord
from data_engine.core.exceptions import ParsingError
from data_engine.ingestion.base.parser import BaseParser
from data_engine.preprocessing.cleaning import clean_label, parse_numeric
from data_engine.preprocessing.dates import parse_flexible_date, parse_month_year_text


class CeaExcelParser(BaseParser):
    """Parses CEA / NPP Daily Generation Reports (DGR1, DGR2) and Monthly 18_col_act workbooks."""

    def parse(self, raw_bytes: bytes, asset: RawAssetRecord) -> list[dict[str, Any]]:
        try:
            excel = pd.ExcelFile(io.BytesIO(raw_bytes), engine="xlrd")
            df = pd.read_excel(excel, sheet_name=excel.sheet_names[0], header=None)
        except Exception as exc:
            raise ParsingError(f"Unable to parse CEA Excel {asset.original_filename}: {exc}") from exc

        report_kind = (asset.metadata or {}).get("report_kind", "")
        if not report_kind:
            lower_name = asset.original_filename.lower()
            if "dgr1" in lower_name:
                report_kind = "dgr1"
            elif "dgr2" in lower_name:
                report_kind = "dgr2"
            elif "18_col_act" in lower_name:
                report_kind = "18_col_act-1"

        if report_kind == "dgr2":
            return self._parse_dgr2(df, asset)
        if report_kind == "dgr1":
            return self._parse_dgr1(df, asset)
        if report_kind == "18_col_act-1":
            return self._parse_monthly_18col_1(df, asset)
        raise ParsingError(f"Unsupported CEA report format: {asset.original_filename}")

    def _extract_report_date(self, df: pd.DataFrame, asset: RawAssetRecord) -> str | None:
        header_text = " ".join(
            clean_label(v) for v in df.iloc[:6].values.flatten() if pd.notna(v)
        )
        m = re.search(r"(\d{2}[/-]\d{2}[/-]\d{4}|\d{2}-[A-Za-z]{3}-\d{4})", header_text)
        if m:
            parsed = parse_flexible_date(m.group(1))
            if parsed:
                return parsed.isoformat()
        if asset.reference_period_start:
            return asset.reference_period_start.isoformat()
        return None

    def _parse_dgr2(self, df: pd.DataFrame, asset: RawAssetRecord) -> list[dict[str, Any]]:
        report_date = self._extract_report_date(df, asset)
        records: list[dict[str, Any]] = []

        current_region: str | None = None
        current_state: str | None = None
        current_sector: str | None = None
        last_heading: str | None = None

        for idx, row in df.iterrows():
            vals = [v for v in row.values if pd.notna(v)]
            if not vals:
                continue

            col0 = clean_label(row.iloc[0]) if len(row) > 0 and pd.notna(row.iloc[0]) else ""
            col1 = clean_label(row.iloc[1]) if len(row) > 1 and pd.notna(row.iloc[1]) else ""

            # Extract numeric summary cells (Monitored MW, Today Prog MU, Today Actual MU, FY Prog MU, FY Actual MU)
            nums = [parse_numeric(v) for v in vals if parse_numeric(v) is not None]

            if len(vals) == 1 and col0 and col0.upper() not in {
                "POWER STATION", "NORTHERN", "WESTERN", "SOUTHERN", "EASTERN", "NORTH EASTERN", "NORTH-EASTERN"
            }:
                last_heading = col0
                continue

            if col0.upper() in {"NORTHERN", "WESTERN", "SOUTHERN", "EASTERN", "NORTH EASTERN", "NORTH-EASTERN"}:
                current_region = col0.title()
                current_state = None
                current_sector = None
                last_heading = None
                continue

            if col0.upper() == "REGION TOTAL" and current_region and len(nums) >= 5:
                records.append(
                    {
                        "report_kind": "dgr2",
                        "report_date": report_date,
                        "geo_label": current_region,
                        "geo_level": "power_region",
                        "sector": "ALL",
                        "fuel_type": "ALL",
                        "monitored_capacity_mw": nums[0],
                        "daily_program_mu": nums[1],
                        "daily_actual_mu": nums[2],
                        "fy_program_mu": nums[3],
                        "fy_actual_mu": nums[4],
                        "row_index": int(idx),
                    }
                )
                continue

            if col0.upper() == "STATE TOTAL" and last_heading and len(nums) >= 5:
                current_state = last_heading
                current_sector = None
                records.append(
                    {
                        "report_kind": "dgr2",
                        "report_date": report_date,
                        "geo_label": current_state,
                        "geo_level": "state",
                        "sector": "ALL",
                        "fuel_type": "ALL",
                        "monitored_capacity_mw": nums[0],
                        "daily_program_mu": nums[1],
                        "daily_actual_mu": nums[2],
                        "fy_program_mu": nums[3],
                        "fy_actual_mu": nums[4],
                        "row_index": int(idx),
                    }
                )
                continue

            if col0.upper().startswith("SECTOR:") and col1 and current_state and len(nums) >= 5:
                current_sector = col1
                continue

            if col0.upper().startswith("TYPE:") and col1 and current_state and len(nums) >= 5:
                records.append(
                    {
                        "report_kind": "dgr2",
                        "report_date": report_date,
                        "geo_label": current_state,
                        "geo_level": "state",
                        "sector": current_sector or "UNKNOWN",
                        "fuel_type": col1,
                        "monitored_capacity_mw": nums[0],
                        "daily_program_mu": nums[1],
                        "daily_actual_mu": nums[2],
                        "fy_program_mu": nums[3],
                        "fy_actual_mu": nums[4],
                        "row_index": int(idx),
                    }
                )

        return records

    def _parse_dgr1(self, df: pd.DataFrame, asset: RawAssetRecord) -> list[dict[str, Any]]:
        report_date = self._extract_report_date(df, asset)
        records: list[dict[str, Any]] = []
        current_region: str | None = None

        for idx, row in df.iterrows():
            vals = [v for v in row.values if pd.notna(v)]
            if not vals:
                continue
            label = clean_label(vals[0])
            upper = label.upper()
            if upper in {"NORTHERN", "WESTERN", "SOUTHERN", "EASTERN", "NORTH EASTERN", "ALL INDIA"}:
                current_region = "India" if upper == "ALL INDIA" else label.title()
                continue
            nums = [parse_numeric(v) for v in vals[1:] if parse_numeric(v) is not None]
            if current_region and upper in {"THERMAL", "HYDRO", "NUCLEAR", "BHUTAN IMP", "TOTAL"} and len(nums) >= 7:
                records.append(
                    {
                        "report_kind": "dgr1",
                        "report_date": report_date,
                        "geo_label": current_region,
                        "geo_level": "country" if current_region == "India" else "power_region",
                        "sector": "ALL",
                        "fuel_type": label,
                        "installed_capacity_mw": nums[0],
                        "monitored_capacity_mw": nums[1],
                        "daily_program_mu": nums[3],
                        "daily_actual_mu": nums[4],
                        "fy_program_mu": nums[5],
                        "fy_actual_mu": nums[6],
                        "row_index": int(idx),
                    }
                )
        return records

    def _parse_monthly_18col_1(
        self, df: pd.DataFrame, asset: RawAssetRecord
    ) -> list[dict[str, Any]]:
        header_text = " ".join(
            clean_label(v) for v in df.iloc[:5].values.flatten() if pd.notna(v)
        )
        bounds = parse_month_year_text(header_text)
        if not bounds and asset.reference_period_start and asset.reference_period_end:
            bounds = (asset.reference_period_start, asset.reference_period_end)
        if not bounds:
            raise ParsingError("Unable to determine monthly period from 18_col_act-1 header.")

        p_start, p_end = bounds
        records: list[dict[str, Any]] = []
        for idx, row in df.iloc[7:].iterrows():
            vals = [v for v in row.values if pd.notna(v)]
            if len(vals) < 4:
                continue
            category = clean_label(vals[0])
            if not category or category.upper().startswith(("NOTE", "SOURCE")):
                continue
            nums = [parse_numeric(v) for v in vals[1:] if parse_numeric(v) is not None]
            if len(nums) >= 4:
                records.append(
                    {
                        "report_kind": "18_col_act-1",
                        "period_start": p_start.isoformat(),
                        "period_end": p_end.isoformat(),
                        "geo_label": "India",
                        "geo_level": "country",
                        "fuel_type": category,
                        "monitored_capacity_mw": nums[0],
                        "monthly_program_gwh": nums[2],
                        "monthly_actual_gwh": nums[3],
                        "row_index": int(idx),
                    }
                )
        return records
