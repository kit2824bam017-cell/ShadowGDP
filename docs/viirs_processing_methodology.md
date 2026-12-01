# NASA VIIRS VNP46A2 Processing Methodology

## Data Status on Current Host

Live Google Earth Engine (GEE) extraction (`projects/sat-io/open-datasets/NASA/VIIRS/VNP46A2` or official Black Marble VNP46A2 collections) requires authenticated GEE credentials (`earthengine authenticate` or `GOOGLE_APPLICATION_CREDENTIALS` + `EARTH_ENGINE_PROJECT`).

Because no GEE credentials are provisioned on the host machine during Milestone 3 verification:
- Real GEE raster extraction is classified as **`IMPLEMENTED_NOT_VERIFIED`** (`auth_required`).
- All raster masking, pixel-centre zonal statistics, district coverage checks, and daily-to-monthly rollup logic are **implemented** and **verified with synthetic multi-band GeoTIFF fixtures**.

## Multi-Band Quality Filtering ([`raster_processor.py`](../data_engine/geospatial/raster_processor.py))

When processing VNP46A2 rasters, primary science observations are strictly separated from gap-filled estimates:

| Band Name | Usage & Filtering Rule |
|---|---|
| `DNB_BRDF_Corrected_NTL` | Primary radiance observation (`nW/cm²/sr`); retained only where high-quality masks pass. |
| `Gap_Filled_DNB_BRDF_Corrected_NTL` | Preserved separately as a gap-filled signal for coverage diagnostics; **never** merged silently as a direct high-quality observation. |
| `Mandatory_Quality_Flag` | Pixel must satisfy `<= 1` (`0 = High Quality Persistent`, `1 = High Quality Ephemeral`). |
| `QF_Cloud_Mask` | Cloud-contaminated pixels excluded (`0 = Confident Clear`). |
| `Snow_Flag` | Snow/ice pixels excluded (`0 = No Snow`). |
| Sanity Bounds | Finite values with `-5.0 <= radiance <= 5000.0` (eliminating sensor saturation/fill sentinels). |

## Zonal Aggregation ([`spatial_aggregation.py`](../data_engine/geospatial/spatial_aggregation.py) & [`district_aggregation.py`](../data_engine/geospatial/district_aggregation.py))

1. **Pixel-Centre Assignment:** District raster masks are built with `rasterio.features.geometry_mask(..., all_touched=False)` so each ~500m pixel is assigned by its pixel centre to at most one district polygon—eliminating border double-counting.
2. **District Summary Metrics:** Computes `mean`, `median`, `min`, `max`, `std`, `p25`, `p75`, `p90`, `total_pixels`, `valid_pixels`, `valid_pixel_percentage`, and `hq_pixel_percentage`.
3. **Explicit District Coverage Thresholds:**
   - `>= 60%` high-quality pixels → `VALID`
   - `40% – < 60%` high-quality pixels → `LOW_COVERAGE` (triggers `WARNING` check in feature validation)
   - `< 40%` high-quality pixels → `INSUFFICIENT_DATA` (`availability_status = "UNAVAILABLE"` / null primary value).
4. **Daily-to-Monthly Composite:** Aggregates daily district observations using valid/low-coverage days (`>= 70%` days in month for `VALID`, `50% – < 70%` for `LOW_COVERAGE`, `< 50%` rejected as `INSUFFICIENT_DATA`).
