from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pyproj import Transformer
from shapely.geometry import MultiPolygon, Point, Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform
from shapely.validation import explain_validity, make_valid

# Projected equal-area CRS (NSIDC EASE-Grid 2.0 Global, EPSG:6933) and India NSF LCC (EPSG:7755)
# Used exclusively for metric area calculation rather than EPSG:4326 lon/lat degrees.
PROJECTED_AREA_CRS = "EPSG:6933"
SOURCE_GEOGRAPHIC_CRS = "EPSG:4326"


@dataclass(frozen=True)
class GeometryValidationResult:
    """Validation and optional controlled repair outcome for one administrative feature."""

    status: str  # ACCEPTED, REPAIRED, REJECTED, SKIPPED
    geometry: MultiPolygon | None
    centroid: Point | None
    area_sq_km: float | None
    validity_reason: str
    was_repaired: bool = False
    warnings: list[str] = field(default_factory=list)


def normalize_admin_name(name: str) -> str:
    """Normalize administrative unit names consistently for deduplication."""
    cleaned = " ".join(str(name).replace("&", " and ").strip().split())
    return cleaned.upper()


def compute_projected_area_sq_km(geom: BaseGeometry, source_crs: str = SOURCE_GEOGRAPHIC_CRS) -> float:
    """Project geometry to equal-area meters CRS and return area in square kilometers."""
    transformer = Transformer.from_crs(source_crs, PROJECTED_AREA_CRS, always_xy=True)
    projected = transform(transformer.transform, geom)
    return round(float(projected.area) / 1_000_000.0, 4)


def reproject_to_wgs84(geom: BaseGeometry, source_crs: str) -> BaseGeometry:
    """Transform geometry from `source_crs` into EPSG:4326 if CRS differs."""
    if source_crs.upper() in {"EPSG:4326", "OGC:CRS84", "WGS84"}:
        return geom
    transformer = Transformer.from_crs(source_crs, SOURCE_GEOGRAPHIC_CRS, always_xy=True)
    return transform(transformer.transform, geom)


def _coerce_multipolygon(geom: BaseGeometry) -> MultiPolygon | None:
    if geom.is_empty:
        return None
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    if isinstance(geom, MultiPolygon):
        return geom
    if hasattr(geom, "geoms"):
        polys = [g for g in geom.geoms if isinstance(g, (Polygon, MultiPolygon)) and not g.is_empty]
        flat: list[Polygon] = []
        for p in polys:
            if isinstance(p, Polygon):
                flat.append(p)
            else:
                flat.extend(list(p.geoms))
        if flat:
            return MultiPolygon(flat)
    return None


def validate_and_normalize_geometry(
    raw_geom: dict[str, Any] | BaseGeometry,
    *,
    source_crs: str = SOURCE_GEOGRAPHIC_CRS,
    allow_repair: bool = True,
) -> GeometryValidationResult:
    """Validate, optionally repair via `make_valid`, coerce to MultiPolygon, and measure km²."""
    try:
        geom = shape(raw_geom) if isinstance(raw_geom, dict) else raw_geom
    except Exception as exc:
        return GeometryValidationResult(
            status="REJECTED",
            geometry=None,
            centroid=None,
            area_sq_km=None,
            validity_reason=f"Geometry parsing failed: {exc}",
        )

    if geom is None or geom.is_empty:
        return GeometryValidationResult(
            status="REJECTED",
            geometry=None,
            centroid=None,
            area_sq_km=None,
            validity_reason="Empty geometry",
        )

    geom = reproject_to_wgs84(geom, source_crs)
    was_repaired = False
    warnings: list[str] = []
    reason = "Valid Geometry"

    if not geom.is_valid:
        reason = explain_validity(geom)
        if not allow_repair:
            return GeometryValidationResult(
                status="REJECTED",
                geometry=None,
                centroid=None,
                area_sq_km=None,
                validity_reason=reason,
            )
        repaired = make_valid(geom)
        if repaired.is_empty or not repaired.is_valid:
            return GeometryValidationResult(
                status="REJECTED",
                geometry=None,
                centroid=None,
                area_sq_km=None,
                validity_reason=f"Unrepairable invalid geometry ({reason})",
            )
        geom = repaired
        was_repaired = True
        warnings.append(f"Repaired invalid geometry via shapely.make_valid ({reason})")

    multi = _coerce_multipolygon(geom)
    if multi is None or multi.is_empty:
        return GeometryValidationResult(
            status="REJECTED",
            geometry=None,
            centroid=None,
            area_sq_km=None,
            validity_reason="Geometry does not contain polygon components",
        )

    area_sq_km = compute_projected_area_sq_km(multi, SOURCE_GEOGRAPHIC_CRS)
    if area_sq_km <= 0.0:
        return GeometryValidationResult(
            status="REJECTED",
            geometry=None,
            centroid=None,
            area_sq_km=area_sq_km,
            validity_reason="Non-positive projected polygon area",
        )
    if area_sq_km < 0.1 or area_sq_km > 4_000_000.0:
        warnings.append(f"Unusual polygon area: {area_sq_km} sq km")

    centroid = multi.representative_point()
    return GeometryValidationResult(
        status="REPAIRED" if was_repaired else "ACCEPTED",
        geometry=multi,
        centroid=centroid,
        area_sq_km=area_sq_km,
        validity_reason=reason,
        was_repaired=was_repaired,
        warnings=warnings,
    )
