# Feature Engineering Pipeline (Milestone 3)

## Overview

The SHADOWGDP feature engineering framework transforms verified raw ingestion feeds and spatial extracts into standardized, versioned, reproducible features stored in `feature_observations`.

Core modules live in [`data_engine/features/`](../data_engine/features/) and [`data_engine/pipelines/`](../data_engine/pipelines/):
- [`feature_registry.py`](../data_engine/features/feature_registry.py) — Declarative metadata specs for 14 registered features (`FEATURE_REGISTRY`).
- [`feature_versioning.py`](../data_engine/features/feature_versioning.py) — Deterministic logic version tracking (`CURRENT_FEATURE_VERSION = "1.0.0"`).
- [`feature_builder.py`](../data_engine/features/feature_builder.py) — Safe numerical transforms (`safe_log1p`, `safe_percentage_change`, `rolling_mean_std`).
- [`feature_validator.py`](../data_engine/features/feature_validator.py) — Multi-check validation (`PASS`, `WARNING`, `FAIL`, `NOT_EVALUATED`) and severities (`INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`).
- [`feature_lineage.py`](../data_engine/features/feature_lineage.py) — Idempotent persistence (`FeaturePersistenceManager`) across PostgreSQL ORM and local JSONL stores.

## Feature Safety & Numerical Guarantees

1. **Zero Division & Negative Log Guards:**
   - `safe_log1p(x)` returns `None` if `x < 0` or non-finite, never coercing missing observations to zero.
   - `safe_percentage_change(current, previous)` returns `None` when `previous == 0` or missing.
2. **Real vs. Unavailable Handling:**
   - Verified real pipelines currently execute against **CEA**, **Ministry of Ports (MoPSW)**, and **MoSPI** real ingested feeds in `storage/processed/`.
   - **NASA VIIRS** pipelines report `auth_required` / `UNAVAILABLE` unless Google Earth Engine credentials are configured, ensuring fixture rasters are never stored as production district features.
3. **No Predictive Leakage:**
   - SEAI weights, GDP/GVA nowcasting regressions, anomaly scores, and forecasts are explicitly excluded from Milestone 3.
