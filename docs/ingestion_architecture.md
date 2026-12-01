# Ingestion Architecture & Data Quality Governance

## 9-Stage Ingestion Contract (`data_engine/ingestion/base/connector.py`)

Every source connector inherits `BaseConnector` and executes:

1. `validate_configuration()` — checks enablement flags & provider credentials (`AuthenticationError` if GEE auth missing).
2. `discover_available_data()` — discovers remote files or API query windows.
3. `fetch()` — retrieves bytes with timeouts, rate limiting, exponential backoff (`tenacity`), and size/MIME checks.
4. `preserve_raw()` — writes immutable raw asset to `storage/raw/{source}/{dataset}/{year}/{month}/` with SHA-256 deduplication and manifest JSON in `storage/manifests/`.
5. `extract()` — source-specific parser extracts raw records.
6. `normalize()` — converts units, Indian financial-year/quarter/month dates, and resolves geography through `CANONICAL_GEOS` (`UNRESOLVED` if unmapped).
7. `validate()` — `ValidationEngine` evaluates structural, statistical, and source-specific rules and classifies each observation as `ACCEPTED`, `ACCEPTED_WITH_WARNINGS`, `QUARANTINED`, or `REJECTED`.
8. `persist()` — writes processed JSONL + quarantine JSON and (when PostgreSQL is active) idempotently stores `source_snapshots`, `observations`, `data_quality_checks`, and `ingestion_errors`, preserving revised values under distinct `vintage` tags.
9. `report_status()` — saves the standardized `IngestionResult` manifest and finalizes `ingestion_runs`.
