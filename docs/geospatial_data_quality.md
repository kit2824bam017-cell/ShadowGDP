# Geospatial & Feature Data Quality Framework

## Validation Statuses & Severities

Every generated feature observation passes through [`validate_feature_value()`](../data_engine/features/feature_validator.py) before persistence:

- **Statuses:** `PASS`, `WARNING`, `FAIL`, `NOT_EVALUATED`
- **Severities:** `INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`

## Validation Rules Applied

1. **Geographic Resolution Compatibility:**
   - Rejects (`FAIL` / `HIGH`) any attempt to store coarse state/country features as district observations without a documented spatial allocation methodology.
2. **Temporal Coverage Adequacy:**
   - Daily-to-monthly rollups below `70%` completeness trigger `WARNING` (`MEDIUM`) or `FAIL` (`HIGH`) depending on severity thresholds; VIIRS districts below `40%` high-quality pixels fail coverage and are marked `UNAVAILABLE`.
3. **Physical Range & Unit Consistency:**
   - Verifies non-negative generation/capacity/cargo quantities, finite numeric values, and strict match against the registered `FeatureDefinitionSpec.unit`.
   - Real ingested CEA station records with zero generation or outage readings trigger `WARNING` / `FAIL` checks faithfully rather than being hidden or dropped silently.

## Quality Endpoints

- `GET /api/v1/features/quality/summary` — Global and per-feature `PASS` / `WARNING` / `FAIL` counts.
- `GET /api/v1/features/quality/checks` — Detailed check records filterable by `feature_code` or `geo_code`.
- `GET /api/v1/features/quality/geography/{geo_unit_id}` — Quality profile for a region.
- `GET /api/v1/features/quality/feature/{feature_code}` — Quality checks for a feature code.
