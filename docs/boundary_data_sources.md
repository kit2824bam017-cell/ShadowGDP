# Boundary Data Sources & Licensing

## Authoritative Datasets Used

All pilot boundaries stored in SHADOWGDP are sourced from the official **geoBoundaries Open Release** API (`https://www.geoboundaries.org/api/current/gbOpen/IND/`). No boundaries are synthesized or manually traced.

| Administrative Level | Provider / Upstream Source | Vintage | License | Features Imported (Pilot) |
|---|---|---|---|---|
| `country` (`IND`) | DataMeet India Community / Election Commission of India (via geoBoundaries `ADM0`) | `2011` | `CC BY 2.5 IN` | `1` (India) |
| `state` (`IND-TN`) | DataMeet India Community / Election Commission of India (via geoBoundaries `ADM1`) | `2011` | `CC BY 2.5 IN` | `1` (Tamil Nadu, `shapeISO: IN-TN`) |
| `district` (`IND-TN-*`) | Pathways Data Pvt. Ltd. / Local Government Directory (`lgdirectory.gov.in`) (via geoBoundaries `ADM2`) | `2021` | `ODbL 1.0` | `74` spatial containment candidates within ADM1 Tamil Nadu bounding geometry |

> **Note on ADM2 District Count:** Tamil Nadu administratively reorganized into **38 districts** by 2021 (and multiple polygon records in `geoBoundaries ADM2` represent split/sub-coastal geometry parts or neighboring enclave intersections during spatial filtering). Each unit retains its upstream `boundary_source`, `boundary_vintage`, and normalized name without inventing codes.

## Geometry Validation & Repair Policy

Implemented in [`data_engine/geospatial/geometry_validator.py`](../data_engine/geospatial/geometry_validator.py):

1. Every polygon is validated using `shapely.Geometry.is_valid` (`O(V)` ring checks).
2. Self-intersections or unclosed rings are repaired deterministically via `shapely.make_valid()` and coerced to `MultiPolygon` (`FORCE 2D`).
3. Empty or non-polygonal artifacts after repair are rejected and never persisted.
4. Centroids use `representative_point()` when geometric centroids fall outside concave or coastal shapes.
5. Original downloaded GeoJSON files are preserved untouched under `storage/raw/boundaries/` with SHA-256 checksums tracked in `boundary_datasets`.

## Vintage Compatibility & Limitations

- `ADM1` (2011) and `ADM2` (2021) differ in boundary vintage because geoBoundaries India `ADM2` reflects the post-2019 district reorganizations (including Chengalpattu, Kallakurichi, Ranipet, Tenkasi, Tirupathur, and Mayiladuthurai), whereas `ADM1` reflects the 2011 state outline.
- Both vintages are tracked separately via `boundary_vintage` on `geo_units` and never merged silently.
- Taluk/subdistrict (`ADM3`) boundaries are supported conceptually by `GeoUnit.level`, pending an authoritative open Survey of India / LGD taluk dataset.
