# Dataset Technical Specification — NASA VIIRS Nighttime Lights (`VNP46A2`)

- **Provider:** NASA EOSDIS / Land, Atmosphere Near real-time Capability for EOS (via Google Earth Engine)
- **Dataset:** `NASA/VIIRS/002/VNP46A2` (VIIRS Lunar Gap-Filled BRDF Nighttime Lights Daily L3 Global 500m)
- **Official Catalog URL:** https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2
- **Access Method:** Google Earth Engine Python API (`earthengine-api`) server-side reductions over target geometries (with future LAADS DAAC adapter capability).
- **Authentication:** Requires Google Earth Engine credentials (`earthengine authenticate` or `GOOGLE_APPLICATION_CREDENTIALS`) and `EARTH_ENGINE_PROJECT` in `.env`.
- **Original Format:** Gridded raster ImageCollection (500 m spatial resolution), exported/reduced to JSON summaries and GeoTIFFs.
- **Observation Frequency:** Daily source imagery; monthly temporal aggregations (`is_derived=True`) produced by `aggregation.py`.
- **Geographic Resolution:** State level (Tamil Nadu pilot) and district level once Milestone 3 geometries are loaded.
- **Historical Availability:** January 2012 – present.
- **Units:** Radiance in $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ (`nW/cm2/sr`).
- **Bands & Selection Rationale:**
  - `DNB_BRDF_Corrected_NTL` — direct high-quality BRDF/lunar-corrected radiance (`Mandatory_Quality_Flag == 0`, clear sky, nighttime, snow-free).
  - `Gap_Filled_DNB_BRDF_Corrected_NTL` — gap-filled radiance stored under a separate `dimension_key` (`band=gap_filled_brdf`) so estimated pixels are never conflated with direct high-quality retrievals.
  - `Mandatory_Quality_Flag`, `QF_Cloud_Mask` (bitwise day/night, land/water, cloud confidence & detection), `Snow_Flag`.
- **Quality & Known Limitations:** Cloud cover during monsoon months reduces direct pixel coverage; observations with `< 10%` pixel coverage are quarantined (`QUARANTINED`) and `< 50%` carry warnings (`ACCEPTED_WITH_WARNINGS`). Ephemeral flares/fires are not silently stripped unless configured.
- **License / Reuse:** NASA Earth Science Data Policy (open with Earthdata / Earth Engine access).
