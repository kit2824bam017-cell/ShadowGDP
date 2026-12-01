import type {
  ApiErrorEnvelope,
  BoundaryCollectionResponse,
  DataCoverageResponse,
  DataQualitySummaryResponse,
  DataSourcesListResponse,
  FeatureDefinitionRead,
  FeatureLineageResponse,
  FeatureObservationsListResponse,
  FeatureQualityCheckRead,
  FeatureQualitySummaryResponse,
  GeographyCoverageResponse,
  GeographyListResponse,
  GeospatialRunsResponse,
  HealthResponse,
  IngestionJobAcceptedResponse,
  IngestionRunsResponse,
  ObservationsListResponse,
  RegionsResponse,
  SystemComponentsResponse,
  SystemStatusResponse,
  ViirsDistrictAggregatesResponse,
} from "@/types/api";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://localhost:8000";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly isNetworkError: boolean;

  constructor(
    message: string,
    options: { status?: number; code?: string; isNetworkError?: boolean } = {}
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = options.status ?? 0;
    this.code = options.code ?? "api_error";
    this.isNetworkError = options.isNetworkError ?? false;
  }
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;

  try {
    response = await fetch(url, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch (err) {
    const reason =
      err instanceof Error ? err.message : "Network request failed";
    throw new ApiClientError(
      `Unable to reach SHADOWGDP backend (${API_BASE_URL}): ${reason}`,
      { status: 0, code: "network_error", isNetworkError: true }
    );
  }

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    let code = `http_${response.status}`;
    try {
      const body = (await response.json()) as ApiErrorEnvelope;
      if (body?.error?.message) {
        message = body.error.message;
        code = body.error.code ?? code;
      } else if (body?.detail) {
        message = body.detail;
      }
    } catch {
      // Response was not JSON; preserve HTTP status message
    }
    throw new ApiClientError(message, {
      status: response.status,
      code,
      isNetworkError: false,
    });
  }

  return (await response.json()) as T;
}

export const shadowGdpApi = {
  getHealth: (): Promise<HealthResponse> =>
    requestJson<HealthResponse>("/api/v1/health"),
  getSystemStatus: (): Promise<SystemStatusResponse> =>
    requestJson<SystemStatusResponse>("/api/v1/system/status"),
  getSystemComponents: (): Promise<SystemComponentsResponse> =>
    requestJson<SystemComponentsResponse>("/api/v1/system/components"),
  getRegions: (geoType?: string): Promise<RegionsResponse> => {
    const query = geoType ? `?geo_type=${encodeURIComponent(geoType)}` : "";
    return requestJson<RegionsResponse>(`/api/v1/regions${query}`);
  },
  getDataSources: (): Promise<DataSourcesListResponse> =>
    requestJson<DataSourcesListResponse>("/api/v1/data-sources"),
  getIngestionRuns: (limit = 25): Promise<IngestionRunsResponse> =>
    requestJson<IngestionRunsResponse>(`/api/v1/ingestion/runs?limit=${limit}`),
  getDataQualitySummary: (): Promise<DataQualitySummaryResponse> =>
    requestJson<DataQualitySummaryResponse>("/api/v1/data-quality/summary"),
  getDataCoverage: (): Promise<DataCoverageResponse> =>
    requestJson<DataCoverageResponse>("/api/v1/data-coverage"),
  getObservations: (params: {
    source?: string;
    limit?: number;
  } = {}): Promise<ObservationsListResponse> => {
    const search = new URLSearchParams();
    if (params.source) search.set("source", params.source);
    search.set("limit", String(params.limit ?? 20));
    return requestJson<ObservationsListResponse>(
      `/api/v1/observations?${search.toString()}`
    );
  },
  triggerIngestionRun: (
    sourceCode: string,
    payload: { dataset_code?: string; limit?: number } = {}
  ): Promise<IngestionJobAcceptedResponse> =>
    requestJson<IngestionJobAcceptedResponse>(
      `/api/v1/ingestion/${encodeURIComponent(sourceCode)}/run`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  triggerBackfill: (
    sourceCode: string,
    payload: {
      start_date: string;
      end_date: string;
      dataset_code?: string;
      confirm_backfill: boolean;
    }
  ): Promise<IngestionJobAcceptedResponse> =>
    requestJson<IngestionJobAcceptedResponse>(
      `/api/v1/ingestion/${encodeURIComponent(sourceCode)}/backfill`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  retryIngestionRun: (runId: string): Promise<IngestionJobAcceptedResponse> =>
    requestJson<IngestionJobAcceptedResponse>(
      `/api/v1/ingestion/runs/${encodeURIComponent(runId)}/retry`,
      { method: "POST" }
    ),
  getGeographyDistricts: (params: {
    state_code?: string;
    search?: string;
  } = {}): Promise<GeographyListResponse> => {
    const search = new URLSearchParams();
    if (params.state_code) search.set("state_code", params.state_code);
    if (params.search) search.set("search", params.search);
    const qs = search.toString();
    return requestJson<GeographyListResponse>(
      `/api/v1/geography/districts${qs ? `?${qs}` : ""}`
    );
  },
  getGeographyBoundaries: (params: {
    level?: string;
    state_code?: string;
  } = {}): Promise<BoundaryCollectionResponse> => {
    const search = new URLSearchParams();
    if (params.level) search.set("level", params.level);
    if (params.state_code) search.set("state_code", params.state_code);
    const qs = search.toString();
    return requestJson<BoundaryCollectionResponse>(
      `/api/v1/geography/boundaries${qs ? `?${qs}` : ""}`
    );
  },
  getGeographyCoverage: (): Promise<GeographyCoverageResponse> =>
    requestJson<GeographyCoverageResponse>("/api/v1/geography/coverage"),
  getGeospatialRuns: (limit = 25): Promise<GeospatialRunsResponse> =>
    requestJson<GeospatialRunsResponse>(`/api/v1/geospatial/runs?limit=${limit}`),
  getViirsDistrictAggregates: (
    limit = 100
  ): Promise<ViirsDistrictAggregatesResponse> =>
    requestJson<ViirsDistrictAggregatesResponse>(
      `/api/v1/geospatial/viirs/district-aggregates?limit=${limit}`
    ),
  getFeatureDefinitions: (): Promise<FeatureDefinitionRead[]> =>
    requestJson<FeatureDefinitionRead[]>("/api/v1/features"),
  getFeatureObservations: (params: {
    feature_code?: string;
    geo_code?: string;
    geo_type?: string;
    frequency?: string;
    quality_status?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<FeatureObservationsListResponse> => {
    const search = new URLSearchParams();
    if (params.feature_code) search.set("feature_code", params.feature_code);
    if (params.geo_code) search.set("geo_code", params.geo_code);
    if (params.geo_type) search.set("geo_type", params.geo_type);
    if (params.frequency) search.set("frequency", params.frequency);
    if (params.quality_status) search.set("quality_status", params.quality_status);
    search.set("limit", String(params.limit ?? 50));
    search.set("offset", String(params.offset ?? 0));
    return requestJson<FeatureObservationsListResponse>(
      `/api/v1/features/observations?${search.toString()}`
    );
  },
  getFeatureLineage: (
    observationId: string
  ): Promise<FeatureLineageResponse> =>
    requestJson<FeatureLineageResponse>(
      `/api/v1/features/lineage/${encodeURIComponent(observationId)}`
    ),
  getFeatureQualitySummary: (): Promise<FeatureQualitySummaryResponse> =>
    requestJson<FeatureQualitySummaryResponse>(
      "/api/v1/features/quality/summary"
    ),
  getFeatureQualityChecks: (params: {
    feature_code?: string;
    geo_code?: string;
  } = {}): Promise<FeatureQualityCheckRead[]> => {
    const search = new URLSearchParams();
    if (params.feature_code) search.set("feature_code", params.feature_code);
    if (params.geo_code) search.set("geo_code", params.geo_code);
    const qs = search.toString();
    return requestJson<FeatureQualityCheckRead[]>(
      `/api/v1/features/quality/checks${qs ? `?${qs}` : ""}`
    );
  },
};
