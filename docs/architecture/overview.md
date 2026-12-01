# SHADOWGDP — Milestone 1 Architecture Overview

## 1. Architectural Style
SHADOWGDP uses a **modular monolith** architecture with strict separation between:
- **Presentation (`frontend/`)**: Next.js App Router, TypeScript, Tailwind CSS, TanStack React Query, MapLibre GL JS, and Recharts.
- **API & Domain Services (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.x, GeoAlchemy2, and Psycopg 3.
- **Spatial Relational Store (`database/`)**: PostgreSQL 16 with PostGIS 3.4+ and `pgcrypto`, managed via Alembic migrations.
- **Future Processing & Modeling (`data_engine/`, `ml_engine/`, `storage/`)**: Package boundaries reserved for Milestones 2–7.

## 2. Connectivity & Telemetry Flow (Milestone 1)

```
Next.js Dashboard (localhost:3000)
   ├── GET /api/v1/health
   ├── GET /api/v1/system/status      ──▶ SQLAlchemy Engine ──▶ PostgreSQL 16 + PostGIS
   ├── GET /api/v1/system/components         (SELECT 1, pg_extension, to_regclass)
   └── GET /api/v1/regions
```

Every status indicator on the frontend reflects live probe results rather than hardcoded health flags:
- If FastAPI is unreachable, the UI renders an explicit `API Offline` error state.
- If FastAPI is online but PostgreSQL is unreachable, `/api/v1/system/status` reports `database.connected = false` with the underlying driver error, and `/api/v1/regions` returns HTTP `503`.
- If PostgreSQL is online without seed records, `/api/v1/regions` returns `items: []`, `seeded: false`, and an explicit unseeded message.

## 3. Core Relational Schema (Milestone 1)
1. `geo_units` — Hierarchical administrative units (`country`, `state`, `district`) with `MultiPolygon` SRID 4326 geometry and GIST spatial index.
2. `data_sources` — Provider metadata, update frequency, and licensing documentation.
3. `ingestion_runs` — Audit log of source retrieval executions and processed record counts.
4. `observations` — Normalized time-period observations with publication timestamps, vintage tracking, quality status, and JSONB metadata.
5. `model_runs` — Training window, hyperparameters, and evaluation metrics for statistical/ML runs.
6. `estimates` — Nowcasts, forecasts, and index values with uncertainty bounds (`lower_bound`, `upper_bound`, `confidence_level`).
