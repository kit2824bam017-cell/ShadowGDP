import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import GeospatialIntelligencePage from "@/app/geospatial-intelligence/page";
import { shadowGdpApi } from "@/lib/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/geospatial-intelligence",
}));

function renderWithQuery(ui: React.ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>
  );
}

describe("Milestone 3 Geospatial Intelligence Page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();

    vi.spyOn(shadowGdpApi, "getGeographyCoverage").mockResolvedValue({
      countries: 1,
      states: 1,
      districts: 38,
      tamil_nadu_districts: 38,
      boundary_vintage: "ADM1:2011|ADM2:2021",
      boundary_source: "geoBoundaries",
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getGeographyDistricts").mockResolvedValue({
      items: [
        {
          id: null,
          code: "IND-TN-CHENNAI",
          name: "Chennai",
          normalized_name: "chennai",
          level: "district",
          parent_code: "IND-TN",
          country_code: "IND",
          state_code: "IND-TN",
          district_code: "3302",
          area_sq_km: 426.0,
          centroid: [80.27, 13.08],
          boundary_source: "geoBoundaries",
          boundary_vintage: "2021",
          boundary_version: "1.0.0",
        },
        {
          id: null,
          code: "IND-TN-COIMBATORE",
          name: "Coimbatore",
          normalized_name: "coimbatore",
          level: "district",
          parent_code: "IND-TN",
          country_code: "IND",
          state_code: "IND-TN",
          district_code: "3303",
          area_sq_km: 4723.0,
          centroid: [76.96, 11.01],
          boundary_source: "geoBoundaries",
          boundary_vintage: "2021",
          boundary_version: "1.0.0",
        },
      ],
      total: 2,
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getGeographyBoundaries").mockResolvedValue({
      type: "FeatureCollection",
      metadata: { source_name: "geoBoundaries" },
      features: [
        {
          type: "Feature",
          properties: {
            code: "IND-TN-CHENNAI",
            name: "Chennai",
            level: "district",
            state_code: "IND-TN",
            area_sq_km: 426.0,
          },
          geometry: {
            type: "Polygon",
            coordinates: [
              [
                [80.2, 13.0],
                [80.3, 13.0],
                [80.3, 13.15],
                [80.2, 13.15],
                [80.2, 13.0],
              ],
            ],
          },
        },
        {
          type: "Feature",
          properties: {
            code: "IND-TN-COIMBATORE",
            name: "Coimbatore",
            level: "district",
            state_code: "IND-TN",
            area_sq_km: 4723.0,
          },
          geometry: {
            type: "Polygon",
            coordinates: [
              [
                [76.8, 10.9],
                [77.1, 10.9],
                [77.1, 11.2],
                [76.8, 11.2],
                [76.8, 10.9],
              ],
            ],
          },
        },
      ],
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getViirsDistrictAggregates").mockResolvedValue({
      source: "nasa_viirs",
      status: "UNAVAILABLE",
      reason: "Google Earth Engine authentication is required.",
      total_district_observations: 0,
      valid_observations: 0,
      items: [],
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getFeatureDefinitions").mockResolvedValue([
      {
        feature_code: "PORT_MONTHLY_CARGO",
        name: "Port Monthly Cargo",
        description: "Monthly total cargo across TN major ports.",
        source_dataset: "ports",
        source_indicator: "cargo_tonnes",
        unit: "thousand_tonnes",
        spatial_resolution: "port",
        temporal_resolution: "monthly",
        aggregation_method: "sum",
        transformation: "identity",
        version: "1.0.0",
        is_active: true,
        configuration: {},
      },
    ]);

    vi.spyOn(shadowGdpApi, "getFeatureObservations").mockResolvedValue({
      items: [
        {
          id: "obs-1",
          feature_code: "PORT_MONTHLY_CARGO",
          geo_code: "PORT-CHENNAI",
          geo_name: "Chennai Port",
          geo_type: "port",
          period_start: "2026-10-01",
          period_end: "2026-10-31",
          original_frequency: "monthly",
          aligned_period: "2026-10",
          alignment_method: "native_monthly",
          alignment_version: "1.0.0",
          availability_status: "AVAILABLE",
          value: 4520.2,
          unit: "thousand_tonnes",
          quality_status: "PASS",
          coverage_percentage: 100.0,
          feature_version: "1.0.0",
          metadata: {},
        },
      ],
      total: 1,
      limit: 100,
      offset: 0,
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getFeatureQualitySummary").mockResolvedValue({
      total_observations: 1,
      pass_count: 1,
      warning_count: 0,
      fail_count: 0,
      not_evaluated_count: 0,
      by_feature: [
        {
          feature_code: "PORT_MONTHLY_CARGO",
          total: 1,
          PASS: 1,
          WARNING: 0,
          FAIL: 0,
        },
      ],
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getGeospatialRuns").mockResolvedValue({
      items: [
        {
          id: "run-1",
          processing_type: "feature_build_ports",
          source_dataset: "ports",
          boundary_version: "1.0.0",
          start_period: null,
          end_period: null,
          status: "completed",
          metrics: { inserted: 14 },
          error_details: null,
          started_at: "2026-12-01T05:00:00Z",
          completed_at: "2026-12-01T05:00:02Z",
        },
      ],
      total: 1,
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getFeatureLineage").mockResolvedValue({
      feature_observation_id: "obs-1",
      feature_code: "PORT_MONTHLY_CARGO",
      geo_code: "PORT-CHENNAI",
      period_start: "2026-10-01",
      period_end: "2026-10-31",
      lineage: {
        source_dataset: "ports",
        source_observation_ids: ["src-port-1"],
        source_file_hashes: ["sha256-123"],
        transformation_steps: ["normalize", "quality_check"],
        transformation_version: "1.0.0",
      },
      quality_checks: [],
    });
  });

  it("renders Tamil Nadu boundaries, VIIRS unavailable state, feature table, and lineage inspector", async () => {
    renderWithQuery(<GeospatialIntelligencePage />);

    await waitFor(() => {
      expect(screen.getByText("38 TN Districts")).toBeInTheDocument();
    });

    expect(
      screen.getByText("Real Earth Engine VIIRS Data Not Yet Extracted")
    ).toBeInTheDocument();
    expect(screen.getByText("Chennai Port")).toBeInTheDocument();
    expect(screen.getByText("feature_build_ports")).toBeInTheDocument();

    // Select Coimbatore district polygon
    const coimbatorePath = screen.getByLabelText("Coimbatore");
    fireEvent.click(coimbatorePath);
    expect(screen.getByText("IND-TN-COIMBATORE")).toBeInTheDocument();

    // Inspect feature lineage
    fireEvent.click(screen.getByRole("button", { name: /Lineage/i }));
    await waitFor(() => {
      expect(screen.getByText("src-port-1")).toBeInTheDocument();
    });
  });

  it("renders error banner when backend geospatial API fails", async () => {
    vi.spyOn(shadowGdpApi, "getGeographyBoundaries").mockRejectedValue(
      new Error("Backend unreachable")
    );

    renderWithQuery(<GeospatialIntelligencePage />);

    await waitFor(() => {
      expect(
        screen.getByText(/Failed to reach geospatial backend endpoints/i)
      ).toBeInTheDocument();
    });
  });
});
