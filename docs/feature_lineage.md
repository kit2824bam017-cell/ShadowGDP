# Feature Lineage & Provenance

Every engineered feature observation persisted in `feature_observations` is linked one-to-one with immutable lineage metadata in `feature_lineage` and verification records in `feature_quality_checks`.

## Lineage Schema

- **`feature_observation_id`** — Foreign key referencing the computed `FeatureObservation`.
- **`source_dataset`** — Upstream category (`cea`, `mospi`, `ports`, or `nasa_viirs`).
- **`source_observation_ids`** — List of normalized source observation IDs from Milestone 2 (`storage/processed/...` or PostgreSQL `observations`).
- **`source_snapshot_ids` / `source_file_hashes`** — Checksums/IDs tying back to the original preserved raw artifact under `storage/raw/`.
- **`geospatial_run_id`** — Reference to `geospatial_processing_runs` tracking execution timestamp and runtime parameters.
- **`boundary_version`** — Boundary release identifier used during spatial join/aggregation.
- **`transformation_steps` & `transformation_version`** — Exact processing pipeline version (`1.0.0`).

## Reproducibility & API Inspection

- Lineage can be queried directly via `GET /api/v1/features/lineage/{observation_id}`.
- In the **Geospatial Intelligence** terminal (`/geospatial-intelligence`), clicking **Lineage** on any row in the **Engineered Feature Explorer** opens the provenance and quality check breakdown for that specific observation.
- Idempotency key: `(feature_definition_id, geo_unit_id, period_start, period_end, aligned_period, feature_version)` guarantees re-running pipelines skips unchanged duplicates without inflating counts.
