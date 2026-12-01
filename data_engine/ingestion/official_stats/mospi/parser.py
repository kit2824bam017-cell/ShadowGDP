from __future__ import annotations

import json
from typing import Any

from data_engine.core.contracts import RawAssetRecord
from data_engine.core.exceptions import ParsingError
from data_engine.ingestion.base.parser import BaseParser


class MospiJsonParser(BaseParser):
    """Parses preserved raw MoSPI JSON response bundles (NAS, IIP)."""

    def parse(self, raw_bytes: bytes, asset: RawAssetRecord) -> list[dict[str, Any]]:
        try:
            payload = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise ParsingError(f"Invalid MoSPI JSON in {asset.original_filename}: {exc}") from exc

        rows = payload.get("data")
        if not isinstance(rows, list):
            raise ParsingError(f"Expected 'data' array in MoSPI payload {asset.original_filename}")

        dataset_code = asset.dataset_code
        parsed: list[dict[str, Any]] = []
        for idx, item in enumerate(rows):
            if not isinstance(item, dict):
                continue
            parsed.append({**item, "_dataset_code": dataset_code, "_row_index": idx})
        return parsed
