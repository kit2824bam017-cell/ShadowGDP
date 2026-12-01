# SHADOWGDP

**AI-Powered Alternative Economic Intelligence Platform**

SHADOWGDP estimates regional economic activity using satellite observations, electricity statistics, port cargo activity, industrial indicators, and official national accounts. Initial geographic focus is **India**, starting with a **Tamil Nadu** pilot architecture that generalizes cleanly to all Indian states, union territories, districts, and international regions.

> **Current Status — Milestone 1 (Foundation):**
> Core monorepo, PostgreSQL 16 + PostGIS 3.4 database schema and Alembic migrations, FastAPI v1 REST API, and Next.js research terminal UI are implemented and connected. Real data connectors, SEAI calculations, nowcasting, and ML pipelines are intentionally excluded until Milestones 2–6; no fabricated economic numbers are displayed.

---

## Architecture Overview

- **Frontend (`frontend/`)**: Next.js (App Router), TypeScript, Tailwind CSS, TanStack React Query, Lucide icons, MapLibre GL JS, and Recharts.
- **Backend (`backend/`)**: Python FastAPI, Pydantic v2, SQLAlchemy 2.x, GeoAlchemy2, Psycopg 3, and Uvicorn.
- **Database (`database/`)**: PostgreSQL 16 + PostGIS 3.4+ (`postgis`, `pgcrypto`), canonical DDL in `database/schema.sql`, and Alembic migrations in `database/migrations/`.
- **Infrastructure (`docker-compose.yml`, `infrastructure/`)**: Containerized PostgreSQL + PostGIS with persistent named volume `shadowgdp_pgdata`, health check, and optional full-stack Dockerfiles.
- **Reserved Milestone Modules**:
  - `data_engine/` — Source ingestion connectors, Data Pulse telemetry, preprocessing, geospatial raster processing, feature engineering, validation (Milestones 2–3, 7).
  - `ml_engine/` — SEAI, GDP/GVA nowcasting, forecasting, anomaly detection, causal inference, Bayesian uncertainty, evaluation (Milestones 4–6).

See [docs/architecture/overview.md](docs/architecture/overview.md) for component diagrams and schema details.

---

## Repository Structure

```text
SHADOWGDP/
├── frontend/                  # Next.js App Router intelligence terminal
│   ├── src/
│   │   ├── app/               # /dashboard, /map, /indicators, /nowcasting, /forecasting,
│   │   │                      # /anomalies, /data-observatory, /methodology, /settings
│   │   ├── components/        # Layout shell, dashboard cards, charts/maps placeholders, UI
│   │   ├── hooks/             # React Query hooks for live backend telemetry
│   │   ├── lib/               # Typed API client (`api.ts`), navigation, utilities
│   │   └── types/             # TypeScript API contracts
│   └── public/                # Static brand assets
├── backend/                   # FastAPI application
│   ├── app/
│   │   ├── api/v1/endpoints/  # health, system, regions
│   │   ├── core/              # Settings validation (`config.py`), logging (`logging.py`)
│   │   ├── db/                # SQLAlchemy engine, session lifecycle, live DB health check
│   │   ├── models/            # ORM models (geo_units, data_sources, ingestion_runs, etc.)
│   │   ├── schemas/           # Pydantic response & error envelopes
│   │   └── services/          # Real-time system status & event diagnostics
│   ├── tests/                 # Pytest unit and integration tests
│   └── alembic.ini            # Alembic configuration pointing to ../database/migrations
├── database/
│   ├── migrations/            # Alembic environment and versioned revisions
│   ├── seeds/                 # Reserved for Milestone 3 boundary seeds
│   └── schema.sql             # Canonical PostgreSQL + PostGIS DDL
├── data_engine/               # Reserved for Milestones 2–3 & 7
├── ml_engine/                 # Reserved for Milestones 4–6
├── storage/                   # Local raw, processed, and model artifact directories (gitignored)
├── notebooks/                 # Exploration and experiment notebooks
├── infrastructure/            # Dockerfiles, postgres-init SQL, PowerShell helper scripts
├── docs/                      # Architecture, datasets, and methodology docs
├── docker-compose.yml
├── .env.example
└── .gitignore
```

---

## Prerequisites

- **Python** 3.11+ (3.12+ recommended)
- **Node.js** 20+ (tested with v24.x) and **npm**
- **Docker Desktop** (or Docker Engine + Docker Compose v2) for PostgreSQL 16 + PostGIS 3.4
- **Git**

---

## Environment Setup

Copy the environment templates before starting services (`.env` files are excluded from Git):

**Windows PowerShell:**
```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
# Or run the helper script:
.\infrastructure\scripts\init-env.ps1
```

**Linux / macOS:**
```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

Edit `.env` and `backend/.env` to set a local `POSTGRES_PASSWORD` (matching in both files).

---

## 1. Start PostgreSQL + PostGIS (Docker)

**Windows PowerShell / Linux / macOS:**
```powershell
docker compose up -d postgres
docker compose ps
```

Verify PostgreSQL is healthy and PostGIS is enabled:
```powershell
docker compose exec postgres psql -U shadowadmin -d shadowgdp -c "SELECT PostGIS_Full_Version();"
```

> **Note:** Database data is persisted in the named Docker volume `shadowgdp_pgdata`.

---

## 2. Backend Setup & Database Migrations

**Windows PowerShell:**
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

# Run Alembic database migrations
Set-Location backend
alembic upgrade head

# Start FastAPI with auto-reload
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Linux / macOS:**
```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt

cd backend
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

FastAPI interactive OpenAPI docs will be available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

---

## 3. Frontend Setup & Startup

Create `frontend/.env.local` if you want to override defaults (optional, defaults to `http://localhost:8000`):
```powershell
Copy-Item frontend\.env.example frontend\.env.local
```

**Windows PowerShell / Linux / macOS:**
```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## API Endpoints (v1)

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Service liveness, version, environment, UTC timestamp |
| `GET` | `/api/v1/system/status` | Live backend status, real PostgreSQL/PostGIS probe, module readiness, runtime events |
| `GET` | `/api/v1/system/components` | Monorepo subsystem inventory |
| `GET` | `/api/v1/regions` | Registered `geo_units` (returns empty unseeded state in Milestone 1, or HTTP `503` if DB is offline) |

---

## Running Automated Tests

### Backend Tests (Pytest)
**Windows PowerShell:**
```powershell
.\backend\.venv\Scripts\pytest.exe backend\tests -v
```

To also run the live PostgreSQL + PostGIS connectivity integration test (requires Docker `postgres` running and migrated):
```powershell
$env:SHADOWGDP_RUN_LIVE_DB_TESTS = "1"
.\backend\.venv\Scripts\pytest.exe backend\tests -v
```

### Frontend Tests & Typecheck
**Windows PowerShell:**
```powershell
Set-Location frontend
npm run typecheck
npm run test
npm run build
```

### Validate Docker Compose Config
```powershell
docker compose config
```

---

## Troubleshooting

- **Frontend displays `API Offline`:**
  Verify FastAPI is running on port `8000` (`http://localhost:8000/api/v1/health`) and `CORS_ORIGINS` in `.env` includes `http://localhost:3000`.
- **System Status shows `Database: Disconnected`:**
  Confirm Docker Desktop is running, `docker compose up -d postgres` succeeded, and `POSTGRES_PASSWORD` matches in root `.env` and `backend/.env`.
- **`/api/v1/regions` returns HTTP `503`:**
  PostgreSQL is offline or `alembic upgrade head` has not been executed yet from `backend/`.
- **PowerShell script execution policy blocks venv activation:**
  Run `.\backend\.venv\Scripts\python.exe` directly or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
