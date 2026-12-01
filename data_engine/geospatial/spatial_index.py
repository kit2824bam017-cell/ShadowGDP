from __future__ import annotations

from shapely.geometry import MultiPolygon, Point
from shapely.strtree import STRtree


class SpatialIndex:
    """In-memory R-tree spatial index backed by Shapely STRtree for fast containment queries."""

    def __init__(self, items: list[tuple[str, MultiPolygon]]) -> None:
        self._codes = [code for code, _ in items]
        self._geoms = [geom for _, geom in items]
        self._tree = STRtree(self._geoms) if self._geoms else None

    def find_containing(self, pt: Point) -> list[str]:
        if self._tree is None:
            return []
        candidate_indices = self._tree.query(pt, predicate="intersects")
        return [
            self._codes[int(idx)]
            for idx in candidate_indices
            if self._geoms[int(idx)].covers(pt)
        ]

    def find_intersecting(self, geom: MultiPolygon) -> list[str]:
        if self._tree is None:
            return []
        candidate_indices = self._tree.query(geom, predicate="intersects")
        return [self._codes[int(idx)] for idx in candidate_indices]
