# Geospatial Architecture (Milestone 3)

## Overview

Milestone 3 adds the spatial intelligence and feature engineering foundation to **SHADOWGDP**. Every spatial boundary, raster extract, temporal alignment, and derived economic indicator is tracked with immutable provenance, versioned logic, and explicit quality flags.

Predictive modeling (SEAI, GDP/GVA nowcasting, forecasting, anomaly detection) is intentionally excluded until Milestones 4–6.

## Architectural Layers

```
Raw Boundaries (geoBoundaries IND ADM0/ADM1/ADM2)
   └─► Geometry Validator (EPSG:4326, make_valid, MultiPolygon, EPSG:6933 area_sq_km)
         └─► GeoUnit & BoundaryDataset (PostGIS + local processed GeoJSON fallback)

NASA VIIRS (VNP46A2 GeoTIFF)          Real Ingested Feeds (CEA, MoPSW Ports, MoSPI)
   └─► VIIRS Mask & Zonal Stats          └─► Spatial Resolution Resolver (native level)
         └─► District Coverage Check           └─► Temporal Alignment & Anti-Lookahead
               └──────────────────────────────────────────┴─► Feature Registry & Builder
                                                                  └─► Quality Validator & Lineage
```

## Key Design Decisions

1. **Separated Coordinate Reference Systems:**
   - **Storage & API interchange:** `EPSG:4326` (WGS 84 lon/lat) for PostGIS `MultiPolygon` geometry (`geo_units.boundary`) and GeoJSON responses.
   - **Geodesic Area Calculation:** Equal-area projection `EPSG:6933` via `pyproj` inside [`data_engine/geospatial/geometry_validator.py`](../data_engine/geospatial/geometry_validator.py). Polygon area is never computed in raw lat/lon degrees.

2. **Strict Boundary Vintage Separation:**
   - `ADM0` and `ADM1` boundaries come from the 2011 DataMeet/ECI geoBoundaries release (`CC BY 2.5 IN`).
   - `ADM2` district boundaries come from the 2021 Pathways Data / Local Government Directory (`lgdirectory.gov.in`) release (`ODbL 1.0`, capturing Tamil Nadu's 38-district configuration).
   - Both vintages are recorded explicitly on every `GeoUnit` and `BoundaryDataset` row (`ADM1:2011|ADM2:2021`) rather than being silently blended.

3. **Geographic Integrity:**
   - State-level electricity capacity, power-station generation, major-port cargo, and national IIP indicators remain at their authentic `state`, `power_station`, `major_port`, or `country` granularity unless a documented regional allocation model is implemented.
   - Tamil Nadu major ports (`PORT-CHENNAI`, `PORT-KAMARAJAR`, `PORT-VOC`) are cataloged with parent `state_code="IND-TN"` without fabricating district-level port shares.

4. **Database & Processed Storage Continuity:**
   - Schema extension [`0003_milestone3_geospatial_features.py`](../database/migrations/versions/0003_milestone3_geospatial_features.py) adds `boundary_datasets`, `geospatial_processing_runs`, `feature_definitions`, `feature_observations`, `feature_lineage`, and `feature_quality_checks`.
   - When PostgreSQL/PostGIS is offline, CLI commands and FastAPI endpoints transparently read verified local boundary GeoJSON and JSONL feature artifacts in `storage/processed/`.
