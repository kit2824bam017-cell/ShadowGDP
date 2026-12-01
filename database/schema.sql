-- SHADOWGDP Canonical Database Schema (Milestone 1 + Milestone 2)
-- Target: PostgreSQL 16 + PostGIS 3.4+

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Geographical Units (countries, states, union territories, districts, ports, regions)
CREATE TABLE IF NOT EXISTS geo_units (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    normalized_name VARCHAR(255),
    code VARCHAR(64) NOT NULL UNIQUE,
    geo_type VARCHAR(64) NOT NULL,
    level VARCHAR(32),
    parent_id UUID REFERENCES geo_units(id) ON DELETE SET NULL,
    country_code VARCHAR(16),
    state_code VARCHAR(32),
    district_code VARCHAR(64),
    boundary geometry(MultiPolygon, 4326),
    area_sq_km DOUBLE PRECISION,
    centroid geometry(Point, 4326),
    boundary_source VARCHAR(255),
    boundary_vintage VARCHAR(64),
    boundary_version VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_geo_units_parent_level_name_vintage UNIQUE (parent_id, geo_type, normalized_name, boundary_vintage)
);

CREATE INDEX IF NOT EXISTS ix_geo_units_geo_type ON geo_units (geo_type);
CREATE INDEX IF NOT EXISTS ix_geo_units_parent_id ON geo_units (parent_id);
CREATE INDEX IF NOT EXISTS ix_geo_units_normalized_name ON geo_units (normalized_name);
CREATE INDEX IF NOT EXISTS ix_geo_units_level ON geo_units (level);
CREATE INDEX IF NOT EXISTS ix_geo_units_state_code ON geo_units (state_code);
CREATE INDEX IF NOT EXISTS ix_geo_units_boundary ON geo_units USING GIST (boundary);
CREATE INDEX IF NOT EXISTS ix_geo_units_centroid ON geo_units USING GIST (centroid);

CREATE TABLE IF NOT EXISTS boundary_datasets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name VARCHAR(255) NOT NULL,
    dataset_name VARCHAR(255) NOT NULL,
    version VARCHAR(64) NOT NULL,
    vintage VARCHAR(64) NOT NULL,
    source_url TEXT,
    license TEXT,
    checksum VARCHAR(64) NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT uq_boundary_dataset_ver UNIQUE (dataset_name, version, checksum)
);

CREATE TABLE IF NOT EXISTS geospatial_processing_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    processing_type VARCHAR(64) NOT NULL,
    source_dataset VARCHAR(128) NOT NULL,
    boundary_version VARCHAR(64),
    start_period DATE,
    end_period DATE,
    status VARCHAR(32) NOT NULL,
    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_details TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_geospatial_runs_type_started ON geospatial_processing_runs (processing_type, started_at DESC);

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

-- 2b. Source Registry Configuration
CREATE TABLE IF NOT EXISTS source_registry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID REFERENCES data_sources(id) ON DELETE SET NULL,
    source_code VARCHAR(64) NOT NULL UNIQUE,
    source_name VARCHAR(255) NOT NULL,
    provider VARCHAR(255) NOT NULL,
    source_type VARCHAR(64) NOT NULL,
    base_url TEXT,
    access_method VARCHAR(64) NOT NULL,
    expected_frequency VARCHAR(64) NOT NULL,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_source_registry_code ON source_registry (source_code);

-- 3. Ingestion Runs
CREATE TABLE IF NOT EXISTS ingestion_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    dataset_code VARCHAR(128),
    trigger_type VARCHAR(32) NOT NULL DEFAULT 'manual',
    status VARCHAR(32) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    records_processed INTEGER NOT NULL DEFAULT 0,
    records_discovered INTEGER NOT NULL DEFAULT 0,
    records_downloaded INTEGER NOT NULL DEFAULT 0,
    records_extracted INTEGER NOT NULL DEFAULT 0,
    records_accepted INTEGER NOT NULL DEFAULT 0,
    records_rejected INTEGER NOT NULL DEFAULT 0,
    records_quarantined INTEGER NOT NULL DEFAULT 0,
    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
    warnings_count INTEGER NOT NULL DEFAULT 0,
    processing_version VARCHAR(64) NOT NULL DEFAULT '0.2.0',
    execution_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS ix_ingestion_runs_source_id ON ingestion_runs (source_id);
CREATE INDEX IF NOT EXISTS ix_ingestion_runs_status ON ingestion_runs (status);
CREATE INDEX IF NOT EXISTS ix_ingestion_runs_started_at ON ingestion_runs (started_at DESC);

-- 3b. Source Snapshots (raw file archival & checksum deduplication)
CREATE TABLE IF NOT EXISTS source_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    ingestion_id UUID REFERENCES ingestion_runs(id) ON DELETE SET NULL,
    dataset_code VARCHAR(128) NOT NULL,
    source_url TEXT,
    original_filename VARCHAR(512) NOT NULL,
    storage_path TEXT NOT NULL,
    mime_type VARCHAR(128),
    file_size BIGINT NOT NULL,
    checksum_sha256 VARCHAR(64) NOT NULL,
    publication_date DATE,
    reference_period_start DATE,
    reference_period_end DATE,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    vintage VARCHAR(64) NOT NULL DEFAULT 'initial',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_source_snapshots_dedup UNIQUE (source_id, dataset_code, checksum_sha256)
);

CREATE INDEX IF NOT EXISTS ix_source_snapshots_checksum ON source_snapshots (checksum_sha256);
CREATE INDEX IF NOT EXISTS ix_source_snapshots_source_dataset ON source_snapshots (source_id, dataset_code);

-- 4. Normalized Source Observations
CREATE TABLE IF NOT EXISTS observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    geo_id UUID NOT NULL REFERENCES geo_units(id) ON DELETE CASCADE,
    source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    ingestion_id UUID REFERENCES ingestion_runs(id) ON DELETE SET NULL,
    dataset_code VARCHAR(128) NOT NULL DEFAULT 'default',
    metric VARCHAR(128) NOT NULL,
    original_metric VARCHAR(255),
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    period_frequency VARCHAR(32) NOT NULL DEFAULT 'unknown',
    value DOUBLE PRECISION,
    original_value DOUBLE PRECISION,
    unit VARCHAR(64) NOT NULL,
    original_unit VARCHAR(64),
    published_at TIMESTAMPTZ,
    retrieved_at TIMESTAMPTZ,
    processed_at TIMESTAMPTZ,
    vintage VARCHAR(64) NOT NULL DEFAULT 'initial',
    revision_status VARCHAR(32) NOT NULL DEFAULT 'initial',
    quality_status VARCHAR(32) NOT NULL DEFAULT 'unverified',
    quality_score DOUBLE PRECISION,
    source_reference TEXT,
    raw_asset_id UUID REFERENCES source_snapshots(id) ON DELETE SET NULL,
    processing_version VARCHAR(64) NOT NULL DEFAULT '0.2.0',
    is_derived BOOLEAN NOT NULL DEFAULT FALSE,
    dimension_key VARCHAR(255) NOT NULL DEFAULT 'default',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_observations_composite UNIQUE (geo_id, source_id, dataset_code, metric, period_start, period_end, vintage, dimension_key)
);

CREATE INDEX IF NOT EXISTS ix_observations_geo_metric_period ON observations (geo_id, metric, period_start, period_end);
CREATE INDEX IF NOT EXISTS ix_observations_source_id ON observations (source_id);
CREATE INDEX IF NOT EXISTS ix_observations_dataset_code ON observations (dataset_code);
CREATE INDEX IF NOT EXISTS ix_observations_quality_status ON observations (quality_status);
CREATE INDEX IF NOT EXISTS ix_observations_published_at ON observations (published_at DESC);

-- 4b. Ingestion Errors
CREATE TABLE IF NOT EXISTS ingestion_errors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ingestion_id UUID NOT NULL REFERENCES ingestion_runs(id) ON DELETE CASCADE,
    source_snapshot_id UUID REFERENCES source_snapshots(id) ON DELETE SET NULL,
    error_type VARCHAR(128) NOT NULL,
    error_message TEXT NOT NULL,
    record_reference VARCHAR(255),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_ingestion_errors_ingestion_id ON ingestion_errors (ingestion_id);

-- 4c. Data Quality Checks
CREATE TABLE IF NOT EXISTS data_quality_checks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ingestion_id UUID NOT NULL REFERENCES ingestion_runs(id) ON DELETE CASCADE,
    observation_id UUID REFERENCES observations(id) ON DELETE SET NULL,
    check_name VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    severity VARCHAR(32) NOT NULL,
    expected_condition TEXT,
    actual_result TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_data_quality_checks_ingestion_id ON data_quality_checks (ingestion_id);
CREATE INDEX IF NOT EXISTS ix_data_quality_checks_status ON data_quality_checks (status);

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

-- 7. Milestone 3 Feature Registry, Observations, Lineage & Quality
CREATE TABLE IF NOT EXISTS feature_definitions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_code VARCHAR(128) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    source_dataset VARCHAR(128) NOT NULL,
    source_indicator VARCHAR(128),
    unit VARCHAR(64) NOT NULL,
    spatial_resolution VARCHAR(64) NOT NULL,
    temporal_resolution VARCHAR(64) NOT NULL,
    aggregation_method VARCHAR(128) NOT NULL,
    transformation VARCHAR(128) NOT NULL,
    version VARCHAR(32) NOT NULL,
    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_feature_def_code_ver UNIQUE (feature_code, version)
);

CREATE INDEX IF NOT EXISTS ix_feature_definitions_code ON feature_definitions (feature_code);

CREATE TABLE IF NOT EXISTS feature_observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_definition_id UUID NOT NULL REFERENCES feature_definitions(id) ON DELETE CASCADE,
    geo_unit_id UUID NOT NULL REFERENCES geo_units(id) ON DELETE CASCADE,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    original_frequency VARCHAR(32) NOT NULL,
    aligned_period VARCHAR(32) NOT NULL,
    alignment_method VARCHAR(64) NOT NULL,
    alignment_version VARCHAR(32) NOT NULL,
    availability_status VARCHAR(32) NOT NULL,
    value DOUBLE PRECISION,
    unit VARCHAR(64) NOT NULL,
    quality_status VARCHAR(32) NOT NULL,
    coverage_percentage DOUBLE PRECISION,
    processing_run_id UUID REFERENCES geospatial_processing_runs(id) ON DELETE SET NULL,
    feature_version VARCHAR(32) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_feature_obs_version UNIQUE (feature_definition_id, geo_unit_id, period_start, period_end, feature_version)
);

CREATE INDEX IF NOT EXISTS ix_feature_obs_geo_period ON feature_observations (geo_unit_id, period_start, period_end);
CREATE INDEX IF NOT EXISTS ix_feature_obs_def_period ON feature_observations (feature_definition_id, period_start);
CREATE INDEX IF NOT EXISTS ix_feature_obs_quality_status ON feature_observations (quality_status);

CREATE TABLE IF NOT EXISTS feature_lineage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_observation_id UUID NOT NULL REFERENCES feature_observations(id) ON DELETE CASCADE,
    source_observation_id UUID REFERENCES observations(id) ON DELETE SET NULL,
    source_snapshot_id UUID REFERENCES source_snapshots(id) ON DELETE SET NULL,
    transformation VARCHAR(128) NOT NULL,
    transformation_version VARCHAR(32) NOT NULL,
    input_quality_status VARCHAR(32),
    output_quality_status VARCHAR(32),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_feature_lineage_feature_obs ON feature_lineage (feature_observation_id);

CREATE TABLE IF NOT EXISTS feature_quality_checks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_observation_id UUID REFERENCES feature_observations(id) ON DELETE CASCADE,
    geospatial_run_id UUID REFERENCES geospatial_processing_runs(id) ON DELETE CASCADE,
    geo_unit_id UUID REFERENCES geo_units(id) ON DELETE SET NULL,
    check_name VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    severity VARCHAR(32) NOT NULL,
    actual_value TEXT,
    expected_value TEXT,
    message TEXT,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_feature_quality_status ON feature_quality_checks (status);
CREATE INDEX IF NOT EXISTS ix_feature_quality_geo ON feature_quality_checks (geo_unit_id);
