import type {
  ApiErrorEnvelope,
  HealthResponse,
  RegionsResponse,
  SystemComponentsResponse,
  SystemStatusResponse,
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
};
