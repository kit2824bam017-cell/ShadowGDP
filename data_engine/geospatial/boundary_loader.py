from __future__ import annotations

import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from shapely.geometry import MultiPolygon, mapping
from sqlalchemy import select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.features import (  # noqa: E402
    BoundaryDataset,
    FeatureQualityCheck,
    GeospatialProcessingRun,
)
from app.models.geo import GeoUnit  # noqa: E402
from data_engine.core.config import DataEngineSettings, get_data_engine_settings  # noqa: E402
from data_engine.geospatial.geometry_validator import (  # noqa: E402
    normalize_admin_name,
    validate_and_normalize_geometry,
)
from data_engine.storage.checksum import sha256_bytes  # noqa: E402


@dataclass
class BoundaryFeatureRecord:
    code: str
    name: str
    normalized_name: str
    level: str
    parent_code: str | None
    country_code: str
    state_code: str | None
    district_code: str | None
    geometry: MultiPolygon
    centroid_lat: float
    centroid_lon: float
    area_sq_km: float
    boundary_source: str
    boundary_vintage: str
    boundary_version: str
    validation_status: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class BoundaryImportReport:
    dataset_name: str
    source_name: str
    vintage: str
    version: str
    license: str
    checksum_sha256: str
    dry_run: bool
    total_features: int = 0
    accepted: int = 0
    repaired: int = 0
    rejected: int = 0
    skipped: int = 0
    duplicates: int = 0
    quality_checks: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    imported_codes: list[str] = field(default_factory=list)
    storage_geojson_path: str | None = None


class BoundaryLoader:
    """Ingests, validates, repairs, and persists hierarchical administrative boundaries."""

    GEOBOUNDARIES_API = "https://www.geoboundaries.org/api/current/gbOpen/IND"

    def __init__(
        self,
        settings: DataEngineSettings | None = None,
        db: Session | None = None,
    ) -> None:
        self.settings = settings or get_data_engine_settings()
        self.db = db
        self.raw_dir = self.settings.storage_root_path / "raw" / "boundaries"
        self.processed_dir = self.settings.storage_root_path / "processed" / "boundaries"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)

    def fetch_geoboundaries_tamil_nadu_pilot(
        self,
        *,
        simplified: bool = True,
        timeout_seconds: int = 60,
    ) -> dict[str, Any]:
        """Download official India ADM0, ADM1 (Tamil Nadu), and ADM2 (Tamil Nadu districts) from geoBoundaries."""
        with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
            meta0 = client.get(f"{self.GEOBOUNDARIES_API}/ADM0/").json()
            meta1 = client.get(f"{self.GEOBOUNDARIES_API}/ADM1/").json()
            meta2 = client.get(f"{self.GEOBOUNDARIES_API}/ADM2/").json()

            key = "simplifiedGeometryGeoJSON" if simplified else "gjDownloadURL"
            adm0_gj = client.get(meta0[key]).json()
            adm1_gj = client.get(meta1[key]).json()
            adm2_gj = client.get(meta2[key]).json()

        return {
            "adm0": {"meta": meta0, "geojson": adm0_gj},
            "adm1": {"meta": meta1, "geojson": adm1_gj},
            "adm2": {"meta": meta2, "geojson": adm2_gj},
        }

    def load_file(self, path: Path) -> tuple[dict[str, Any], str]:
        """Load GeoJSON directly or Shapefile/GeoPackage via GeoPandas into GeoJSON dict."""
        raw_bytes = path.read_bytes()
        checksum = sha256_bytes(raw_bytes)
        if path.suffix.lower() in {".geojson", ".json"}:
            return json.loads(raw_bytes.decode("utf-8")), checksum

        import geopandas as gpd

        gdf = gpd.read_file(path)
        if gdf.crs is not None and str(gdf.crs).upper() != "EPSG:4326":
            gdf = gdf.to_crs("EPSG:4326")
        return json.loads(gdf.to_json()), checksum

    def import_geoboundaries_pilot(
        self,
        *,
        bundle: dict[str, Any] | None = None,
        simplified: bool = True,
        dry_run: bool = False,
        include_all_india_states: bool = True,
    ) -> BoundaryImportReport:
        """Import India country, states (incl. Tamil Nadu), and Tamil Nadu districts."""
        if bundle is None:
            bundle = self.fetch_geoboundaries_tamil_nadu_pilot(simplified=simplified)

        adm0_meta = bundle["adm0"]["meta"]
        adm1_meta = bundle["adm1"]["meta"]
        adm2_meta = bundle["adm2"]["meta"]

        adm0_raw = json.dumps(bundle["adm0"]["geojson"]).encode("utf-8")
        adm1_raw = json.dumps(bundle["adm1"]["geojson"]).encode("utf-8")
        adm2_raw = json.dumps(bundle["adm2"]["geojson"]).encode("utf-8")
        combined_checksum = sha256_bytes(adm0_raw + adm1_raw + adm2_raw)

        if not dry_run:
            (self.raw_dir / f"geoBoundaries_IND_ADM0_{adm0_meta.get('boundaryYearRepresented','2011')}.geojson").write_bytes(adm0_raw)
            (self.raw_dir / f"geoBoundaries_IND_ADM1_{adm1_meta.get('boundaryYearRepresented','2011')}.geojson").write_bytes(adm1_raw)
            (self.raw_dir / f"geoBoundaries_IND_ADM2_{adm2_meta.get('boundaryYearRepresented','2021')}.geojson").write_bytes(adm2_raw)

        report = BoundaryImportReport(
            dataset_name="geoBoundaries-IND-TN-Pilot",
            source_name=f"geoBoundaries ({adm1_meta.get('boundarySource')} / {adm2_meta.get('boundarySource')})",
            vintage=f"ADM1:{adm1_meta.get('boundaryYearRepresented','2011')}|ADM2:{adm2_meta.get('boundaryYearRepresented','2021')}",
            version=str(adm2_meta.get("boundaryID") or "gbOpen-2021"),
            license=f"ADM1: {adm1_meta.get('boundaryLicense')} | ADM2: {adm2_meta.get('boundaryLicense')}",
            checksum_sha256=combined_checksum,
            dry_run=dry_run,
        )

        validated_records: list[BoundaryFeatureRecord] = []
        seen_keys: set[tuple[str | None, str, str, str]] = set()
        tn_geom: MultiPolygon | None = None

        # 1. Country (ADM0)
        for feat in bundle["adm0"]["geojson"].get("features", []):
            report.total_features += 1
            res = validate_and_normalize_geometry(feat.get("geometry"))
            if res.status == "REJECTED" or res.geometry is None or res.centroid is None or res.area_sq_km is None:
                report.rejected += 1
                report.errors.append(f"ADM0 India rejected: {res.validity_reason}")
                continue
            if res.status == "REPAIRED":
                report.repaired += 1
            else:
                report.accepted += 1
            validated_records.append(
                BoundaryFeatureRecord(
                    code="IND",
                    name="India",
                    normalized_name="INDIA",
                    level="country",
                    parent_code=None,
                    country_code="IND",
                    state_code=None,
                    district_code=None,
                    geometry=res.geometry,
                    centroid_lat=round(res.centroid.y, 6),
                    centroid_lon=round(res.centroid.x, 6),
                    area_sq_km=res.area_sq_km,
                    boundary_source=str(adm0_meta.get("boundarySource", "geoBoundaries")),
                    boundary_vintage=str(adm0_meta.get("boundaryYearRepresented", "2011")),
                    boundary_version=str(adm0_meta.get("boundaryID", "IND-ADM0")),
                    validation_status=res.status,
                    warnings=res.warnings,
                )
            )
            break

        # 2. States (ADM1)
        for feat in bundle["adm1"]["geojson"].get("features", []):
            props = feat.get("properties") or {}
            name = str(props.get("shapeName") or "").strip()
            norm = normalize_admin_name(name)
            is_tn = "TAMIL NADU" in norm
            if not include_all_india_states and not is_tn:
                continue

            report.total_features += 1
            res = validate_and_normalize_geometry(feat.get("geometry"))
            if res.status == "REJECTED" or res.geometry is None or res.centroid is None or res.area_sq_km is None:
                report.rejected += 1
                report.errors.append(f"ADM1 {name} rejected: {res.validity_reason}")
                continue

            iso_code = str(props.get("shapeISO") or "").strip()
            state_code = iso_code.replace("IN-", "IND-") if iso_code.startswith("IN-") else f"IND-{norm[:8].replace(' ', '_')}"
            if is_tn:
                state_code = "IND-TN"
                tn_geom = res.geometry

            vintage = str(adm1_meta.get("boundaryYearRepresented", "2011"))
            dedup_key = ("IND", "state", norm, vintage)
            if dedup_key in seen_keys:
                report.duplicates += 1
                report.skipped += 1
                continue
            seen_keys.add(dedup_key)

            if res.status == "REPAIRED":
                report.repaired += 1
            else:
                report.accepted += 1

            validated_records.append(
                BoundaryFeatureRecord(
                    code=state_code,
                    name=name,
                    normalized_name=norm,
                    level="state",
                    parent_code="IND",
                    country_code="IND",
                    state_code=state_code,
                    district_code=None,
                    geometry=res.geometry,
                    centroid_lat=round(res.centroid.y, 6),
                    centroid_lon=round(res.centroid.x, 6),
                    area_sq_km=res.area_sq_km,
                    boundary_source=str(adm1_meta.get("boundarySource", "geoBoundaries")),
                    boundary_vintage=vintage,
                    boundary_version=str(adm1_meta.get("boundaryID", "IND-ADM1")),
                    validation_status=res.status,
                    warnings=res.warnings,
                )
            )

        # 3. Tamil Nadu Districts (ADM2 filtered spatially within Tamil Nadu ADM1 polygon)
        adm2_vintage = str(adm2_meta.get("boundaryYearRepresented", "2021"))
        for feat in bundle["adm2"]["geojson"].get("features", []):
            props = feat.get("properties") or {}
            dist_name = str(props.get("shapeName") or "").strip()
            if not dist_name:
                continue

            res = validate_and_normalize_geometry(feat.get("geometry"))
            if res.status == "REJECTED" or res.geometry is None or res.centroid is None or res.area_sq_km is None:
                continue

            # Explicit spatial containment check against Tamil Nadu ADM1 geometry
            # (handles coastal buffer tolerance of ~0.05 deg if ADM1 2011 & ADM2 2021 coastline varies slightly)
            if tn_geom is not None:
                in_tn = tn_geom.covers(res.centroid) or tn_geom.buffer(0.02).covers(res.centroid)
                if not in_tn:
                    continue

            report.total_features += 1
            norm = normalize_admin_name(dist_name)
            dedup_key = ("IND-TN", "district", norm, adm2_vintage)
            if dedup_key in seen_keys:
                report.duplicates += 1
                report.skipped += 1
                continue
            seen_keys.add(dedup_key)

            slug = "".join(ch if ch.isalnum() else "_" for ch in norm).strip("_")[:24]
            dist_code = f"IND-TN-DIST-{slug}"
            if res.status == "REPAIRED":
                report.repaired += 1
            else:
                report.accepted += 1

            warnings = list(res.warnings)
            if tn_geom is not None and not tn_geom.covers(res.centroid):
                warnings.append("Representative point falls within 0.02 deg coastal buffer of 2011 ADM1 boundary.")

            validated_records.append(
                BoundaryFeatureRecord(
                    code=dist_code,
                    name=dist_name,
                    normalized_name=norm,
                    level="district",
                    parent_code="IND-TN",
                    country_code="IND",
                    state_code="IND-TN",
                    district_code=dist_code,
                    geometry=res.geometry,
                    centroid_lat=round(res.centroid.y, 6),
                    centroid_lon=round(res.centroid.x, 6),
                    area_sq_km=res.area_sq_km,
                    boundary_source=str(adm2_meta.get("boundarySource", "geoBoundaries")),
                    boundary_vintage=adm2_vintage,
                    boundary_version=str(props.get("shapeID") or adm2_meta.get("boundaryID", "IND-ADM2")),
                    validation_status=res.status,
                    warnings=warnings,
                )
            )

        for rec in validated_records:
            report.imported_codes.append(rec.code)
            report.quality_checks.append(
                {
                    "geo_code": rec.code,
                    "check_name": "boundary_geometry_validation",
                    "status": "WARNING" if rec.warnings or rec.validation_status == "REPAIRED" else "PASS",
                    "severity": "LOW" if rec.warnings else "INFO",
                    "actual_value": f"area={rec.area_sq_km}km2, status={rec.validation_status}",
                    "message": "; ".join(rec.warnings) if rec.warnings else "Valid MultiPolygon in EPSG:4326",
                }
            )

        if not dry_run:
            gj_path = self._write_local_geojson_catalog(validated_records, report)
            report.storage_geojson_path = str(gj_path.relative_to(self.settings.storage_root_path).as_posix())
            if self.db is not None:
                self._persist_to_db(validated_records, report)

        return report

    def _write_local_geojson_catalog(
        self,
        records: list[BoundaryFeatureRecord],
        report: BoundaryImportReport,
    ) -> Path:
        features = []
        for rec in records:
            features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "code": rec.code,
                        "name": rec.name,
                        "normalized_name": rec.normalized_name,
                        "level": rec.level,
                        "parent_code": rec.parent_code,
                        "country_code": rec.country_code,
                        "state_code": rec.state_code,
                        "district_code": rec.district_code,
                        "area_sq_km": rec.area_sq_km,
                        "centroid": [rec.centroid_lon, rec.centroid_lat],
                        "boundary_source": rec.boundary_source,
                        "boundary_vintage": rec.boundary_vintage,
                        "boundary_version": rec.boundary_version,
                        "validation_status": rec.validation_status,
                    },
                    "geometry": mapping(rec.geometry),
                }
            )
        out_path = self.processed_dir / "tamil_nadu_pilot_boundaries.geojson"
        out_path.write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "metadata": {
                        "dataset_name": report.dataset_name,
                        "source_name": report.source_name,
                        "vintage": report.vintage,
                        "license": report.license,
                        "checksum_sha256": report.checksum_sha256,
                        "generated_at": datetime.now(timezone.utc).isoformat(),
                    },
                    "features": features,
                }
            ),
            encoding="utf-8",
        )
        return out_path

    def _persist_to_db(
        self,
        records: list[BoundaryFeatureRecord],
        report: BoundaryImportReport,
    ) -> None:
        assert self.db is not None
        is_postgres = self.db.bind is not None and self.db.bind.dialect.name == "postgresql"

        run = GeospatialProcessingRun(
            processing_type="boundary_import",
            source_dataset=report.dataset_name,
            boundary_version=report.version,
            status="completed",
            configuration={"dry_run": False},
            metrics={
                "total_features": report.total_features,
                "accepted": report.accepted,
                "repaired": report.repaired,
                "rejected": report.rejected,
                "skipped": report.skipped,
            },
            completed_at=datetime.now(timezone.utc),
        )
        self.db.add(run)
        self.db.flush()

        existing_ds = self.db.scalar(
            select(BoundaryDataset).where(
                BoundaryDataset.dataset_name == report.dataset_name,
                BoundaryDataset.version == report.version,
                BoundaryDataset.checksum == report.checksum_sha256,
            )
        )
        if existing_ds is None:
            self.db.add(
                BoundaryDataset(
                    source_name=report.source_name,
                    dataset_name=report.dataset_name,
                    version=report.version,
                    vintage=report.vintage,
                    source_url=self.GEOBOUNDARIES_API,
                    license=report.license,
                    checksum=report.checksum_sha256,
                    extra_metadata={"storage_geojson_path": report.storage_geojson_path},
                )
            )

        code_to_id: dict[str, uuid.UUID] = {}
        for rec in records:
            parent_id = code_to_id.get(rec.parent_code) if rec.parent_code else None
            if rec.parent_code and parent_id is None:
                parent_row = self.db.scalar(
                    select(GeoUnit).where(GeoUnit.code == rec.parent_code)
                )
                if parent_row is not None:
                    parent_id = parent_row.id

            existing_geo = self.db.scalar(
                select(GeoUnit).where(GeoUnit.code == rec.code)
            )
            geom_val = f"SRID=4326;{rec.geometry.wkt}" if is_postgres else rec.geometry.wkt
            cent_val = (
                f"SRID=4326;POINT({rec.centroid_lon} {rec.centroid_lat})"
                if is_postgres
                else f"POINT({rec.centroid_lon} {rec.centroid_lat})"
            )

            if existing_geo is None:
                geo = GeoUnit(
                    name=rec.name,
                    normalized_name=rec.normalized_name,
                    code=rec.code,
                    geo_type=rec.level,
                    level=rec.level,
                    parent_id=parent_id,
                    country_code=rec.country_code,
                    state_code=rec.state_code,
                    district_code=rec.district_code,
                    boundary=geom_val,
                    area_sq_km=rec.area_sq_km,
                    centroid=cent_val,
                    boundary_source=rec.boundary_source,
                    boundary_vintage=rec.boundary_vintage,
                    boundary_version=rec.boundary_version,
                )
                self.db.add(geo)
                self.db.flush()
            else:
                geo = existing_geo
                geo.name = rec.name
                geo.normalized_name = rec.normalized_name
                geo.level = rec.level
                geo.parent_id = parent_id or geo.parent_id
                geo.country_code = rec.country_code
                geo.state_code = rec.state_code
                geo.district_code = rec.district_code
                geo.boundary = geom_val
                geo.area_sq_km = rec.area_sq_km
                geo.centroid = cent_val
                geo.boundary_source = rec.boundary_source
                geo.boundary_vintage = rec.boundary_vintage
                geo.boundary_version = rec.boundary_version
                geo.updated_at = datetime.now(timezone.utc)
                self.db.flush()

            code_to_id[rec.code] = geo.id

        for chk in report.quality_checks:
            self.db.add(
                FeatureQualityCheck(
                    geospatial_run_id=run.id,
                    geo_unit_id=code_to_id.get(chk["geo_code"]),
                    check_name=chk["check_name"],
                    status=chk["status"],
                    severity=chk["severity"],
                    actual_value=chk["actual_value"],
                    expected_value="Valid MultiPolygon in EPSG:4326",
                    message=chk["message"],
                )
            )
        self.db.commit()
