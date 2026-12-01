from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from data_engine.core.contracts import RawAssetRecord


class BaseParser(ABC):
    """Extracts raw structured records from preserved raw source assets."""

    @abstractmethod
    def parse(self, raw_bytes: bytes, asset: RawAssetRecord) -> list[dict[str, Any]]:
        """Parse raw bytes into raw extracted dictionaries."""
