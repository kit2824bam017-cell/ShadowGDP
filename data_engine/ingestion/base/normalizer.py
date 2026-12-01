from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from data_engine.core.contracts import NormalizedObservation, RawAssetRecord


class BaseNormalizer(ABC):
    """Transforms extracted source records into unified NormalizedObservation models."""

    @abstractmethod
    def normalize(
        self,
        records: list[dict[str, Any]],
        asset: RawAssetRecord,
    ) -> list[NormalizedObservation]:
        """Normalize extracted dictionaries into canonical observations."""
