from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from data_engine.core.exceptions import AuthenticationError, DataEngineError
from data_engine.ingestion.satellite.viirs.config import ViirsConfig


def check_earth_engine_credentials(project_id: str | None = None) -> tuple[bool, str]:
    """Check whether Earth Engine credentials and optional project ID are configured."""
    creds_path = Path.home() / ".config" / "earthengine" / "credentials"
    has_creds_file = creds_path.exists()
    has_service_account = bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS"))

    if not has_creds_file and not has_service_account:
        return (
            False,
            "Google Earth Engine credentials not found. Run `earthengine authenticate` "
            "or configure GOOGLE_APPLICATION_CREDENTIALS and EARTH_ENGINE_PROJECT.",
        )

    if project_id:
        return True, f"Credentials available (project={project_id})."
    return True, "Credentials available (default project)."


class EarthEngineViirsClient:
    """Server-side Google Earth Engine client for NASA/VIIRS/002/VNP46A2."""

    def __init__(self, project_id: str | None = None, config: ViirsConfig | None = None) -> None:
        self.project_id = project_id
        self.config = config or ViirsConfig()
        self._ee: Any = None

    def initialize(self) -> None:
        ok, message = check_earth_engine_credentials(self.project_id)
        if not ok:
            raise AuthenticationError(message)

        try:
            import ee  # type: ignore[import-untyped]
        except ImportError as exc:
            raise DataEngineError(
                "earthengine-api is not installed in the active environment."
            ) from exc

        try:
            if self.project_id:
                ee.Initialize(project=self.project_id)
            else:
                ee.Initialize()
            self._ee = ee
        except Exception as exc:
            raise AuthenticationError(
                f"Google Earth Engine initialization failed: {exc}"
            ) from exc

    def fetch_daily_tamil_nadu_summaries(
        self,
        start_date: date,
        end_date: date,
    ) -> bytes:
        """Query server-side VNP46A2 reductions over Tamil Nadu and return raw JSON bytes."""
        if self._ee is None:
            self.initialize()
        ee = self._ee

        # Use authoritative FAO GAUL Level 1 boundary for Tamil Nadu when available in GEE,
        # intersecting with configured bounding box for safety.
        gaul = ee.FeatureCollection("FAO/GAUL/2015/level1").filter(
            ee.Filter.eq("ADM1_NAME", "Tamil Nadu")
        )
        bbox = ee.Geometry.Rectangle(list(self.config.tamil_nadu_bbox))
        region = ee.Algorithms.If(gaul.size().gt(0), gaul.geometry(), bbox)
        region_geom = ee.Geometry(region)

        end_exclusive = (end_date + timedelta(days=1)).isoformat()
        collection = (
            ee.ImageCollection(self.config.collection_id)
            .filterDate(start_date.isoformat(), end_exclusive)
            .filterBounds(region_geom)
        )

        def _reduce_image(img: Any) -> Any:
            qa = img.select("Mandatory_Quality_Flag")
            qf = img.select("QF_Cloud_Mask")
            snow = img.select("Snow_Flag")

            # Bit 0 == 0 (nighttime), Bits 6-7 < 2 (clear sky), Snow == 0
            night_mask = qf.bitwiseAnd(1).eq(0)
            clear_mask = qf.rightShift(6).bitwiseAnd(3).lt(2)
            snow_free = snow.eq(0)

            direct_mask = qa.eq(0).And(night_mask).And(clear_mask).And(snow_free)
            gap_mask = qa.lte(2).And(night_mask).And(snow_free)

            direct_band = img.select("DNB_BRDF_Corrected_NTL").updateMask(direct_mask)
            gap_band = img.select("Gap_Filled_DNB_BRDF_Corrected_NTL").updateMask(gap_mask)
            total_band = img.select("Gap_Filled_DNB_BRDF_Corrected_NTL")

            direct_stats = direct_band.reduceRegion(
                reducer=ee.Reducer.mean()
                .combine(ee.Reducer.median(), sharedInputs=True)
                .combine(ee.Reducer.percentile([90]), sharedInputs=True)
                .combine(ee.Reducer.count(), sharedInputs=True),
                geometry=region_geom,
                scale=self.config.scale_meters,
                maxPixels=1e8,
                bestEffort=True,
            )
            gap_stats = gap_band.reduceRegion(
                reducer=ee.Reducer.mean()
                .combine(ee.Reducer.median(), sharedInputs=True)
                .combine(ee.Reducer.count(), sharedInputs=True),
                geometry=region_geom,
                scale=self.config.scale_meters,
                maxPixels=1e8,
                bestEffort=True,
            )
            total_count = total_band.reduceRegion(
                reducer=ee.Reducer.count(),
                geometry=region_geom,
                scale=self.config.scale_meters,
                maxPixels=1e8,
                bestEffort=True,
            )

            return ee.Feature(
                None,
                {
                    "date": img.date().format("YYYY-MM-dd"),
                    "system_index": img.get("system:index"),
                    "direct_mean": direct_stats.get("DNB_BRDF_Corrected_NTL_mean"),
                    "direct_median": direct_stats.get("DNB_BRDF_Corrected_NTL_median"),
                    "direct_p90": direct_stats.get("DNB_BRDF_Corrected_NTL_p90"),
                    "high_quality_pixel_count": direct_stats.get("DNB_BRDF_Corrected_NTL_count"),
                    "gap_filled_mean": gap_stats.get("Gap_Filled_DNB_BRDF_Corrected_NTL_mean"),
                    "gap_filled_median": gap_stats.get("Gap_Filled_DNB_BRDF_Corrected_NTL_median"),
                    "valid_pixel_count": gap_stats.get("Gap_Filled_DNB_BRDF_Corrected_NTL_count"),
                    "total_pixel_count": total_count.get("Gap_Filled_DNB_BRDF_Corrected_NTL"),
                },
            )

        features = collection.map(_reduce_image).getInfo()
        payload = {
            "collection": self.config.collection_id,
            "region_code": self.config.target_region_code,
            "region_name": self.config.target_region_name,
            "scale_meters": self.config.scale_meters,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "features": features.get("features", []),
        }
        return json.dumps(payload, indent=2).encode("utf-8")
