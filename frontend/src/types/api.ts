export type ApiStatusLevel = "ok" | "degraded";

export interface HealthResponse {
  project_name: string;
  status: ApiStatusLevel;
  version: string;
  environment: string;
  timestamp: string;
}

export interface DatabaseStatus {
  status: "connected" | "disconnected";
  connected: boolean;
  latency_ms: number | null;
  database_name: string | null;
  postgis_enabled: boolean;
  postgis_version: string | null;
  pgcrypto_enabled: boolean;
  schema_initialized: boolean;
  tables_present: string[];
  geo_units_count: number | null;
  data_sources_count: number | null;
  error: string | null;
}

export type ModuleReadinessStatus =
  | "not_configured"
  | "awaiting_data"
  | "not_available"
  | "not_initialized"
  | "ready";

export interface IntelligenceModuleStatus {
  key: string;
  name: string;
  status: ModuleReadinessStatus;
  label: string;
  detail: string;
  target_milestone: string;
}

export interface SetupProgressItem {
  key: string;
  label: string;
  completed: boolean;
  detail: string;
}

export interface SystemEvent {
  id: string;
  timestamp: string;
  level: "info" | "warning" | "error";
  source: string;
  message: string;
}

export interface SystemStatusResponse {
  project_name: string;
  backend_status: "online";
  environment: string;
  version: string;
  timestamp: string;
  database: DatabaseStatus;
  data_pipeline_status: "not_configured" | "awaiting_data" | "active";
  data_pipeline_label: string;
  initialization_status: "foundation_incomplete" | "foundation_ready";
  modules: IntelligenceModuleStatus[];
  setup_progress: SetupProgressItem[];
  recent_events: SystemEvent[];
}

export interface ComponentMetadata {
  id: string;
  name: string;
  layer:
    | "frontend"
    | "backend"
    | "database"
    | "data_engine"
    | "ml_engine"
    | "infrastructure";
  status: string;
  description: string;
  milestone: string;
}

export interface SystemComponentsResponse {
  project_name: string;
  milestone: string;
  components: ComponentMetadata[];
  timestamp: string;
}

export interface GeoUnitRead {
  id: string;
  name: string;
  code: string;
  geo_type: string;
  parent_id: string | null;
  created_at: string;
}

export interface RegionsResponse {
  items: GeoUnitRead[];
  total: number;
  seeded: boolean;
  message: string;
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
  };
  detail?: string;
}

export interface DataSourceSummary {
  source_code: string;
  source_name: string;
  provider: string;
  source_type: string;
  base_url: string;
  access_method: string;
  expected_frequency: string;
  is_enabled: boolean;
  connection_status: string;
  last_successful_ingestion: string | null;
  latest_reference_period: string | null;
  accepted_observations: number;
  quarantined_observations: number;
  rejected_observations: number;
  raw_file_count: number;
  latest_run_status: string | null;
  latest_run_id: string | null;
  quality_status: string;
  warnings_count: number;
  datasets: string[];
  description: string;
  license_info: string;
}

export interface DataSourcesListResponse {
  items: DataSourceSummary[];
  total: number;
  db_connected: boolean;
  message: string;
}

export interface IngestionRunRead {
  id: string;
  source_code: string;
  source_name: string;
  dataset_code: string | null;
  trigger_type: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  records_discovered: number;
  records_downloaded: number;
  records_extracted: number;
  records_accepted: number;
  records_rejected: number;
  records_quarantined: number;
  duplicates_skipped: number;
  warnings_count: number;
  duration_seconds: number | null;
  error_message: string | null;
}

export interface IngestionRunsResponse {
  items: IngestionRunRead[];
  total: number;
  db_connected: boolean;
}

export interface IngestionJobAcceptedResponse {
  job_id: string;
  source_code: string;
  trigger_type: string;
  status: string;
  message: string;
}

export interface DataQualitySourceBreakdown {
  source_code: string;
  accepted: number;
  quarantined: number;
  rejected: number;
  duplicates: number;
  warnings: number;
}

export interface DataQualitySummaryResponse {
  total_accepted: number;
  total_accepted_with_warnings: number;
  total_quarantined: number;
  total_rejected: number;
  total_duplicates_skipped: number;
  total_warnings: number;
  by_source: DataQualitySourceBreakdown[];
  db_connected: boolean;
}

export interface DataCoverageItem {
  source_code: string;
  dataset_code: string;
  frequency: string;
  first_available_period: string | null;
  latest_available_period: string | null;
  accepted_observations: number;
  geographic_coverage: string[];
  last_updated_at: string | null;
}

export interface DataCoverageResponse {
  items: DataCoverageItem[];
  db_connected: boolean;
}

export interface ObservationRead {
  id: string;
  source_code: string;
  dataset_code: string;
  geo_code: string;
  geo_name: string;
  geo_type: string;
  metric: string;
  original_metric: string | null;
  period_start: string;
  period_end: string;
  period_frequency: string;
  value: number | null;
  original_value: number | null;
  unit: string;
  original_unit: string | null;
  vintage: string;
  revision_status: string;
  quality_status: string;
  is_derived: boolean;
  dimension_key: string;
}

export interface ObservationsListResponse {
  items: ObservationRead[];
  total: number;
  limit: number;
  offset: number;
  db_connected: boolean;
}
