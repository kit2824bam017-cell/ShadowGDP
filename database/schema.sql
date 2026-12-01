-- SHADOWGDP Canonical Database Schema (Milestone 1 Foundation)
-- Target: PostgreSQL 16 + PostGIS 3.4+

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Geographical Units (countries, states, union territories, districts, custom zones)
CREATE TABLE IF NOT EXISTS geo_units (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    code VARCHAR(64) NOT NULL UNIQUE,
    geo_type VARCHAR(64) NOT NULL,
    parent_id UUID REFERENCES geo_units(id) ON DELETE SET NULL,
    boundary geometry(MultiPolygon, 4326),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_geo_units_geo_type ON geo_units (geo_type);
CREATE INDEX IF NOT EXISTS ix_geo_units_parent_id ON geo_units (parent_id);
CREATE INDEX IF NOT EXISTS ix_geo_units_boundary ON geo_units USING GIST (boundary);

-- 2. Data Sources Registry
CREATE TABLE IF NOT EXISTS data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL UNIQUE,
    provider VARCHAR(255) NOT NULL,
    source_url TEXT,
    frequency VARCHAR(64),
    description TEXT,
    license_info TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Ingestion Runs
CREATE TABLE IF NOT EXISTS ingestion_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    records_processed INTEGER NOT NULL DEFAULT 0,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS ix_ingestion_runs_source_id ON ingestion_runs (source_id);
CREATE INDEX IF NOT EXISTS ix_ingestion_runs_status ON ingestion_runs (status);
CREATE INDEX IF NOT EXISTS ix_ingestion_runs_started_at ON ingestion_runs (started_at DESC);

-- 4. Normalized Source Observations
CREATE TABLE IF NOT EXISTS observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    geo_id UUID NOT NULL REFERENCES geo_units(id) ON DELETE CASCADE,
    source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    ingestion_id UUID REFERENCES ingestion_runs(id) ON DELETE SET NULL,
    metric VARCHAR(128) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    value DOUBLE PRECISION,
    unit VARCHAR(64) NOT NULL,
    published_at TIMESTAMPTZ,
    vintage VARCHAR(64) NOT NULL DEFAULT 'initial',
    quality_status VARCHAR(32) NOT NULL DEFAULT 'unverified',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_observations_natural UNIQUE (geo_id, source_id, metric, period_start, period_end, vintage)
);

CREATE INDEX IF NOT EXISTS ix_observations_geo_metric_period ON observations (geo_id, metric, period_start, period_end);
CREATE INDEX IF NOT EXISTS ix_observations_source_id ON observations (source_id);
CREATE INDEX IF NOT EXISTS ix_observations_published_at ON observations (published_at DESC);

-- 5. Model Runs
CREATE TABLE IF NOT EXISTS model_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_name VARCHAR(128) NOT NULL,
    model_version VARCHAR(64) NOT NULL,
    target_metric VARCHAR(128) NOT NULL,
    training_start DATE NOT NULL,
    training_end DATE NOT NULL,
    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
    evaluation_metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_model_runs_name_version ON model_runs (model_name, model_version);
CREATE INDEX IF NOT EXISTS ix_model_runs_target_metric ON model_runs (target_metric);

-- 6. Model Estimates & Forecasts
CREATE TABLE IF NOT EXISTS estimates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES model_runs(id) ON DELETE CASCADE,
    geo_id UUID NOT NULL REFERENCES geo_units(id) ON DELETE CASCADE,
    metric VARCHAR(128) NOT NULL,
    reference_period DATE NOT NULL,
    estimate DOUBLE PRECISION NOT NULL,
    lower_bound DOUBLE PRECISION,
    upper_bound DOUBLE PRECISION,
    confidence_level DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_estimates_geo_metric_period ON estimates (geo_id, metric, reference_period);
CREATE INDEX IF NOT EXISTS ix_estimates_model_id ON estimates (model_id);
