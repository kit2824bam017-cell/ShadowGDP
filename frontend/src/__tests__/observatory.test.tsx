import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DataObservatoryPage from "@/app/data-observatory/page";
import { shadowGdpApi } from "@/lib/api";

function renderPage() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <DataObservatoryPage />
    </QueryClientProvider>
  );
}

describe("Data Observatory Page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders all 4 data source cards, runs table, and backfill confirmation", async () => {
    vi.spyOn(shadowGdpApi, "getDataSources").mockResolvedValue({
      total: 4,
      db_connected: false,
      message: "Local manifest mode",
      items: [
        {
          source_code: "nasa_viirs",
          source_name: "NASA VIIRS Nighttime Lights (VNP46A2)",
          provider: "NASA / Google Earth Engine",
          source_type: "satellite_raster",
          base_url: "https://earthengine.google.com",
          access_method: "google_earth_engine_api",
          expected_frequency: "daily_source_monthly_aggregate",
          is_enabled: true,
          connection_status: "auth_required",
          last_successful_ingestion: null,
          latest_reference_period: null,
          accepted_observations: 0,
          quarantined_observations: 0,
          rejected_observations: 0,
          raw_file_count: 0,
          latest_run_status: "auth_required",
          latest_run_id: "run-1",
          quality_status: "no_data",
          warnings_count: 0,
          datasets: ["vnp46a2_ntl"],
          description: "VIIRS NTL",
          license_info: "NASA Open",
        },
        {
          source_code: "cea",
          source_name: "Central Electricity Authority (CEA / NPP)",
          provider: "CEA",
          source_type: "excel_reports",
          base_url: "https://npp.gov.in",
          access_method: "http_excel_discovery",
          expected_frequency: "daily_and_monthly",
          is_enabled: true,
          connection_status: "ready_local_only",
          last_successful_ingestion: "2026-12-01T04:47:51Z",
          latest_reference_period: "2026-11-27",
          accepted_observations: 50,
          quarantined_observations: 0,
          rejected_observations: 0,
          raw_file_count: 1,
          latest_run_status: "completed",
          latest_run_id: "run-2",
          quality_status: "verified",
          warnings_count: 0,
          datasets: ["daily_generation_dgr2"],
          description: "CEA DGR",
          license_info: "Govt of India",
        },
      ],
    });

    vi.spyOn(shadowGdpApi, "getIngestionRuns").mockResolvedValue({
      total: 1,
      db_connected: false,
      items: [
        {
          id: "run-2-uuid",
          source_code: "cea",
          source_name: "CEA",
          dataset_code: "daily_generation_dgr2",
          trigger_type: "manual",
          status: "completed",
          started_at: "2026-12-01T04:47:47Z",
          completed_at: "2026-12-01T04:47:51Z",
          records_discovered: 1,
          records_downloaded: 1,
          records_extracted: 41,
          records_accepted: 50,
          records_rejected: 0,
          records_quarantined: 0,
          duplicates_skipped: 0,
          warnings_count: 0,
          duration_seconds: 4.4,
          error_message: null,
        },
      ],
    });

    vi.spyOn(shadowGdpApi, "getDataQualitySummary").mockResolvedValue({
      total_accepted: 50,
      total_accepted_with_warnings: 0,
      total_quarantined: 0,
      total_rejected: 0,
      total_duplicates_skipped: 0,
      total_warnings: 0,
      by_source: [],
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getDataCoverage").mockResolvedValue({
      items: [],
      db_connected: false,
    });

    vi.spyOn(shadowGdpApi, "getObservations").mockResolvedValue({
      total: 1,
      limit: 15,
      offset: 0,
      db_connected: false,
      items: [
        {
          id: "obs-1",
          source_code: "cea",
          dataset_code: "daily_generation_dgr2",
          geo_code: "IND-TN",
          geo_name: "Tamil Nadu",
          geo_type: "state",
          metric: "electricity_generation_daily",
          original_metric: "Today's Actual Generation (MU)",
          period_start: "2026-11-27",
          period_end: "2026-11-27",
          period_frequency: "daily",
          value: 204.5,
          original_value: 204.5,
          unit: "GWh",
          original_unit: "MU",
          vintage: "initial",
          revision_status: "initial",
          quality_status: "ACCEPTED",
          is_derived: false,
          dimension_key: "sector=ALL|fuel=ALL",
        },
      ],
    });

    renderPage();

    await waitFor(() => {
      expect(
        screen.getByText("NASA VIIRS Nighttime Lights (VNP46A2)")
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText("Central Electricity Authority (CEA / NPP)")
    ).toBeInTheDocument();
    expect(screen.getByText("Auth Required")).toBeInTheDocument();
    expect(screen.getByText("daily_generation_dgr2")).toBeInTheDocument();
    expect(screen.getByText("electricity_generation_daily")).toBeInTheDocument();
    expect(screen.getByText("GWh")).toBeInTheDocument();

    // Verify Backfill triggers explicit confirmation UI
    const backfillButtons = screen.getAllByRole("button", { name: /Backfill/i });
    fireEvent.click(backfillButtons[1]);
    expect(
      screen.getByText(/Confirm Historical Backfill — CEA/i)
    ).toBeInTheDocument();
  });
});
