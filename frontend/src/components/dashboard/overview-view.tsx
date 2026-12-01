"use client";

import {
  Activity,
  AlertCircle,
  Cpu,
  Database,
  RefreshCw,
  Server,
  Workflow,
} from "lucide-react";

import { EventsFeed } from "@/components/dashboard/events-feed";
import { ModuleStatusList } from "@/components/dashboard/module-status-list";
import { SetupChecklist } from "@/components/dashboard/setup-checklist";
import { StatusCard } from "@/components/dashboard/status-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useHealthQuery, useSystemStatusQuery } from "@/hooks/use-system-status";
import { API_BASE_URL } from "@/lib/api";
import { formatUtcTimestamp } from "@/lib/utils";

export function OverviewView() {
  const healthQuery = useHealthQuery();
  const statusQuery = useSystemStatusQuery();

  const isLoading = healthQuery.isLoading || statusQuery.isLoading;
  const isApiOffline = healthQuery.isError || statusQuery.isError;
  const statusData = statusQuery.data;
  const db = statusData?.database;

  const errorMessage =
    (statusQuery.error instanceof Error ? statusQuery.error.message : null) ??
    (healthQuery.error instanceof Error ? healthQuery.error.message : null);

  return (
    <div className="space-y-6">
      {/* 1. Welcome Header */}
      <section className="flex flex-col justify-between gap-4 border-b border-slate-800/80 pb-4 md:flex-row md:items-end">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="info" className="font-mono">
              MILESTONE 1 · FOUNDATION
            </Badge>
            <Badge variant="muted" className="font-mono">
              PILOT: TAMIL NADU, INDIA
            </Badge>
          </div>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-slate-100 sm:text-2xl">
            SHADOWGDP Economic Intelligence
          </h1>
          <p className="mt-1 max-w-3xl text-xs leading-relaxed text-slate-400">
            Alternative economic intelligence terminal integrating satellite
            nighttime lights, electricity telemetry, port cargo movements, and
            official national accounts. No synthetic economic metrics are
            displayed while data pipelines are unconfigured.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              void healthQuery.refetch();
              void statusQuery.refetch();
            }}
          >
            <RefreshCw
              className={
                healthQuery.isFetching || statusQuery.isFetching
                  ? "h-3.5 w-3.5 animate-spin"
                  : "h-3.5 w-3.5"
              }
            />
            Refresh Status
          </Button>
        </div>
      </section>

      {/* Explicit Connection Failure Alert */}
      {isApiOffline ? (
        <div
          role="alert"
          className="flex flex-col justify-between gap-3 rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200 sm:flex-row sm:items-center"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <div>
              <div className="font-semibold text-rose-100">
                Backend API Offline ({API_BASE_URL})
              </div>
              <p className="mt-0.5 text-rose-200/80">
                {errorMessage ??
                  "Unable to reach FastAPI endpoints. Ensure the backend service is running and CORS allows this origin."}
              </p>
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              void healthQuery.refetch();
              void statusQuery.refetch();
            }}
          >
            Retry Connection
          </Button>
        </div>
      ) : null}

      {/* 2–5. Platform, Backend API, Database, and Data Pipeline Status Cards */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatusCard
          title="Platform Status"
          value={
            isApiOffline
              ? "Degraded"
              : statusData?.initialization_status === "foundation_ready"
                ? "Foundation Ready"
                : "Initialized (Partial)"
          }
          badgeLabel={
            isApiOffline
              ? "API Unreachable"
              : statusData?.initialization_status === "foundation_ready"
                ? "Ready"
                : "Pending DB/Schema"
          }
          tone={
            isApiOffline
              ? "offline"
              : statusData?.initialization_status === "foundation_ready"
                ? "online"
                : "warning"
          }
          detail={
            isApiOffline
              ? "Platform telemetry cannot be verified while backend API is offline."
              : statusData?.initialization_status === "foundation_ready"
                ? "Backend, PostgreSQL, PostGIS, and core migrations are verified."
                : "Backend is online, but PostgreSQL or schema migrations require attention."
          }
          meta={`Checked: ${formatUtcTimestamp(statusData?.timestamp)}`}
          icon={<Cpu className="h-3.5 w-3.5 text-sky-400" />}
          loading={isLoading}
        />

        <StatusCard
          title="Backend API"
          value={isApiOffline ? "Offline" : "Online"}
          badgeLabel={isApiOffline ? "Disconnected" : "HTTP 200 OK"}
          tone={isApiOffline ? "offline" : "online"}
          detail={
            isApiOffline
              ? `No response from ${API_BASE_URL}/api/v1/health.`
              : `FastAPI v${healthQuery.data?.version ?? statusData?.version ?? "0.1.0"} responding in ${healthQuery.data?.environment ?? "development"} mode.`
          }
          meta={`Endpoint: ${API_BASE_URL}`}
          icon={<Server className="h-3.5 w-3.5 text-sky-400" />}
          loading={isLoading}
        />

        <StatusCard
          title="PostgreSQL + PostGIS"
          value={
            isApiOffline
              ? "Unknown"
              : db?.connected
                ? "Connected"
                : "Disconnected"
          }
          badgeLabel={
            isApiOffline
              ? "Unverified"
              : db?.connected
                ? db.postgis_enabled
                  ? "PostGIS Active"
                  : "No PostGIS"
                : "Offline"
          }
          tone={
            isApiOffline
              ? "muted"
              : db?.connected
                ? db.postgis_enabled
                  ? "online"
                  : "warning"
                : "offline"
          }
          detail={
            isApiOffline
              ? "Database health requires an active backend connection."
              : db?.connected
                ? `Database '${db.database_name}' reachable (${db.latency_ms ?? "—"} ms). Tables: ${db.tables_present.length}/6.`
                : db?.error ?? "PostgreSQL container is not reachable."
          }
          meta={
            db?.postgis_version
              ? `PostGIS: ${db.postgis_version}`
              : "Target: PostgreSQL 16 + PostGIS 3.4"
          }
          icon={<Database className="h-3.5 w-3.5 text-sky-400" />}
          loading={isLoading}
        />

        <StatusCard
          title="Data Pipeline"
          value={statusData?.data_pipeline_label ?? "Not configured"}
          badgeLabel="Data Not Initialized"
          tone="muted"
          detail="Automated connectors (NASA VIIRS, CEA, MoSPI, Ports) are scheduled for Milestone 2."
          meta="SEAI: Awaiting data · Nowcast: N/A"
          icon={<Workflow className="h-3.5 w-3.5 text-sky-400" />}
          loading={isLoading}
        />
      </section>

      {/* Zero-fabrication Analytical Baseline Notice */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-3.5 w-3.5 text-sky-400" />
            <span>Analytical Signals Baseline</span>
          </CardTitle>
          <Badge variant="muted">No Fabricated Metrics</Badge>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "SEAI Composite Index", value: "Awaiting data" },
              { label: "National GDP Nowcast", value: "Not available" },
              { label: "Tamil Nadu GSDP / GVA", value: "Not available" },
              { label: "Active Economic Anomalies", value: "Not initialized" },
            ].map((metric) => (
              <div
                key={metric.label}
                className="rounded-md border border-slate-800/90 bg-slate-950/60 p-3"
              >
                <div className="text-[11px] uppercase tracking-wider text-slate-400">
                  {metric.label}
                </div>
                <div className="mt-1.5 font-mono text-sm font-medium text-slate-300">
                  {metric.value}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* 6 & 8. Modules Status + Setup Progress */}
      <section className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <ModuleStatusList
            modules={statusData?.modules}
            loading={isLoading}
            offline={isApiOffline}
          />
        </div>
        <div className="lg:col-span-2">
          <SetupChecklist
            items={statusData?.setup_progress}
            loading={isLoading}
            offline={isApiOffline}
          />
        </div>
      </section>

      {/* 7. Recent System Events */}
      <section>
        <EventsFeed
          events={statusData?.recent_events}
          loading={isLoading}
          offline={isApiOffline}
        />
      </section>
    </div>
  );
}
