from __future__ import annotations

import io
import re
from typing import Any

import pdfplumber

from data_engine.core.contracts import RawAssetRecord
from data_engine.core.exceptions import ParsingError
from data_engine.ingestion.base.parser import BaseParser
from data_engine.preprocessing.cleaning import clean_label, parse_numeric
from data_engine.preprocessing.dates import parse_month_year_text


class PortsPdfParser(BaseParser):
    """Extracts structured port-wise and commodity-wise tables from ShipMin TRW PDFs."""

    def parse(self, raw_bytes: bytes, asset: RawAssetRecord) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        p_start = asset.reference_period_start
        p_end = asset.reference_period_end

        if not p_start or not p_end:
            bounds = parse_month_year_text(asset.original_filename)
            if bounds:
                p_start, p_end = bounds

        try:
            with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
                for page_idx, page in enumerate(pdf.pages):
                    tables = page.extract_tables() or []
                    for table in tables:
                        if not table:
                            continue
                        header_blob = " ".join(
                            clean_label(cell)
                            for row in table[:4]
                            for cell in row
                            if cell
                        ).lower()

                        if "major port" in header_blob and "cargo handled" in header_blob and "commodity" not in header_blob:
                            records.extend(
                                self._parse_port_wise_table(
                                    table, page_idx + 1, p_start, p_end
                                )
                            )
                        elif "commodity-wise" in header_blob or "principal" in header_blob:
                            records.extend(
                                self._parse_commodity_table(
                                    table, page_idx + 1, p_start, p_end
                                )
                            )
        except Exception as exc:
            raise ParsingError(
                f"Failed extracting tables from {asset.original_filename}: {exc}"
            ) from exc

        return records

    def _parse_port_wise_table(
        self,
        table: list[list[str | None]],
        page_num: int,
        p_start: Any,
        p_end: Any,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        current_port: str | None = None
        unit = "Tonnes"

        for row in table:
            cells = [clean_label(c) for c in row]
            joined = " ".join(c for c in cells if c).lower()
            if "(in tonnes)" in joined:
                unit = "Tonnes"
                continue
            if "(in million tonnes)" in joined or "(in mmt)" in joined:
                unit = "MMT"
                continue

            # Skip header & column-number rows
            if not any(cells) or cells[0] in {"S. No.", "S.No.", "(1)"} or "name of ports" in joined:
                continue

            # Identify port name + traffic type (Overseas / Coastal / Total)
            port_cell = cells[1] if len(cells) > 1 else ""
            traffic_cell = cells[2] if len(cells) > 2 else ""

            if port_cell and not port_cell.isdigit():
                current_port = port_cell

            if not current_port:
                continue

            if "total" in joined and not traffic_cell:
                traffic_cell = "Total"
                if "all" in joined or "major ports" in joined:
                    current_port = "All Major Ports"

            if traffic_cell.lower() not in {"overseas", "coastal", "total"}:
                # Sometimes Total row puts 'Total' in col 1 or col 2
                if any(c.lower() == "total" for c in cells[:3]):
                    traffic_cell = "Total"
                else:
                    continue

            nums = [parse_numeric(c) for c in cells[3:]]
            # Col (4)=Prev Year Month, (5)=Current Year Month, (6)=% share, (7)=% change
            curr_val = nums[1] if len(nums) > 1 else None
            yoy_pct = nums[3] if len(nums) > 3 else None

            if curr_val is not None:
                out.append(
                    {
                        "table_kind": "port_wise",
                        "page": page_num,
                        "port_name": current_port,
                        "traffic_type": traffic_cell.title(),
                        "value": curr_val,
                        "yoy_pct": yoy_pct,
                        "unit": unit,
                        "period_start": p_start.isoformat() if p_start else None,
                        "period_end": p_end.isoformat() if p_end else None,
                        "revision_status": "advance",
                    }
                )
        return out

    def _parse_commodity_table(
        self,
        table: list[list[str | None]],
        page_num: int,
        p_start: Any,
        p_end: Any,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        current_group: str | None = None
        unit = "Tonnes"

        for row in table:
            cells = [clean_label(c) for c in row]
            joined = " ".join(c for c in cells if c).lower()
            if "(in tonnes)" in joined:
                unit = "Tonnes"
                continue
            if not any(cells) or "principal" in joined or cells[0] == "(1)":
                continue

            group_cell = cells[0] if len(cells) > 0 else ""
            item_cell = cells[1] if len(cells) > 1 else ""
            if group_cell:
                current_group = group_cell

            commodity_name = item_cell or current_group
            if not commodity_name:
                continue

            nums = [parse_numeric(c) for c in cells[3:]]
            curr_val = nums[1] if len(nums) > 1 else None
            if curr_val is not None:
                out.append(
                    {
                        "table_kind": "commodity_wise",
                        "page": page_num,
                        "principal_group": current_group or "General",
                        "commodity": commodity_name,
                        "value": curr_val,
                        "unit": unit,
                        "period_start": p_start.isoformat() if p_start else None,
                        "period_end": p_end.isoformat() if p_end else None,
                        "revision_status": "advance",
                    }
                )
        return out
