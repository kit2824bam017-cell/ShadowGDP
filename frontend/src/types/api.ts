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
