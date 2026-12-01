import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { OverviewView } from "@/components/dashboard/overview-view";
import { AppShell } from "@/components/layout/app-shell";
import { shadowGdpApi } from "@/lib/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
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

describe("SHADOWGDP Foundation Dashboard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders sidebar navigation with all 9 required routes", () => {
    vi.spyOn(shadowGdpApi, "getHealth").mockReturnValue(new Promise(() => {}));
    vi.spyOn(shadowGdpApi, "getSystemStatus").mockReturnValue(
      new Promise(() => {})
    );

    renderWithQuery(
      <AppShell>
        <OverviewView />
      </AppShell>
    );

    const expectedLinks: Array<[string, string]> = [
      ["Overview", "/dashboard"],
      ["Economic Map", "/map"],
      ["Indicators", "/indicators"],
      ["Nowcasting", "/nowcasting"],
      ["Forecasting", "/forecasting"],
      ["Anomaly Detection", "/anomalies"],
      ["Data Observatory", "/data-observatory"],
      ["Methodology", "/methodology"],
      ["Settings", "/settings"],
    ];

    for (const [label, href] of expectedLinks) {
      const link = screen.getByRole("link", { name: new RegExp(label, "i") });
      expect(link).toHaveAttribute("href", href);
    }
  });

  it("displays explicit loading state while backend requests are pending", () => {
    vi.spyOn(shadowGdpApi, "getHealth").mockReturnValue(new Promise(() => {}));
    vi.spyOn(shadowGdpApi, "getSystemStatus").mockReturnValue(
      new Promise(() => {})
    );

    renderWithQuery(
      <AppShell>
        <OverviewView />
      </AppShell>
    );

    expect(screen.getByText("Checking API...")).toBeInTheDocument();
    expect(
      screen.getByText("SHADOWGDP Economic Intelligence")
    ).toBeInTheDocument();
  });

  it("displays explicit API offline alert when backend fails", async () => {
    vi.spyOn(shadowGdpApi, "getHealth").mockRejectedValue(
      new Error("Network error: connection refused")
    );
    vi.spyOn(shadowGdpApi, "getSystemStatus").mockRejectedValue(
      new Error("Network error: connection refused")
    );

    renderWithQuery(
      <AppShell>
        <OverviewView />
      </AppShell>
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    expect(screen.getByText("API Offline")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Retry Connection/i })
    ).toBeInTheDocument();
  });

  it("renders live connected status and non-fabricated module states when backend responds", async () => {
    vi.spyOn(shadowGdpApi, "getHealth").mockResolvedValue({
      project_name: "SHADOWGDP",
      status: "ok",
      version: "0.1.0",
      environment: "development",
      timestamp: "2026-11-30T10:00:00Z",
    });

    vi.spyOn(shadowGdpApi, "getSystemStatus").mockResolvedValue({
      project_name: "SHADOWGDP",
      backend_status: "online",
      environment: "development",
      version: "0.1.0",
      timestamp: "2026-11-30T10:00:00Z",
      database: {
        status: "connected",
        connected: true,
        latency_ms: 3.1,
        database_name: "shadowgdp",
        postgis_enabled: true,
        postgis_version: "3.4",
        pgcrypto_enabled: true,
        schema_initialized: true,
        tables_present: [
          "geo_units",
          "data_sources",
          "ingestion_runs",
          "observations",
          "model_runs",
          "estimates",
        ],
        geo_units_count: 0,
        data_sources_count: 0,
        error: null,
      },
      data_pipeline_status: "not_configured",
      data_pipeline_label: "Not configured",
      initialization_status: "foundation_ready",
      modules: [
        {
          key: "data_integration",
          name: "Data Integration",
          status: "not_configured",
          label: "Not configured",
          detail: "Scheduled for Milestone 2.",
          target_milestone: "Milestone 2",
        },
        {
          key: "seai",
          name: "Shadow Economic Activity Index (SEAI)",
          status: "awaiting_data",
          label: "Awaiting data",
          detail: "Awaiting signal ingestion.",
          target_milestone: "Milestone 4",
        },
      ],
      setup_progress: [
        {
          key: "backend_api",
          label: "FastAPI service online",
          completed: true,
          detail: "Running v0.1.0.",
        },
      ],
      recent_events: [
        {
          id: "evt-1",
          timestamp: "2026-11-30T10:00:00Z",
          level: "info",
          source: "backend",
          message: "SHADOWGDP API v0.1.0 started.",
        },
      ],
    });

    renderWithQuery(
      <AppShell>
        <OverviewView />
      </AppShell>
    );

    await waitFor(() => {
      expect(screen.getByText("API Online")).toBeInTheDocument();
    });
    expect(screen.getByText("Foundation Ready")).toBeInTheDocument();
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(screen.getByText("PostGIS Active")).toBeInTheDocument();
    expect(screen.getAllByText("Awaiting data").length).toBeGreaterThan(0);
    expect(
      screen.getByText("SHADOWGDP API v0.1.0 started.")
    ).toBeInTheDocument();
  });
});
