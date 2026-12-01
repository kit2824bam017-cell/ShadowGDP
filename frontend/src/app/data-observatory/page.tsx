"use client";

import { useState } from "react";
import {
  AlertCircle,
  Database,
  History,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useDataCoverageQuery,
  useDataQualitySummaryQuery,
  useDataSourcesQuery,
  useIngestionRunsQuery,
  useObservationsQuery,
  useRetryRunMutation,
  useTriggerBackfillMutation,
  useTriggerIngestionMutation,
} from "@/hooks/use-observatory";
import { formatUtcTimestamp } from "@/lib/utils";
import type { DataSourceSummary, IngestionRunRead } from "@/types/api";

function getConnectionBadge(status: string) {
  if (status === "ready") return { variant: "online" as const, label: "Ready (DB)" };
  if (status === "ready_local_only")
    return { variant: "info" as const, label: "Ready (Local Storage)" };
  if (status === "auth_required")
    return { variant: "warning" as const, label: "Auth Required" };
  return { variant: "muted" as const, label: status };
}

function getRunBadge(status: string) {
  if (status === "completed") return "online" as const;
  if (status === "partial" || status === "auth_required" || status === "running")
    return "warning" as const;
  if (status === "failed") return "offline" as const;
  return "muted" as const;
}

export default function DataObservatoryPage() {
  const sourcesQuery = useDataSourcesQuery();
  const runsQuery = useIngestionRunsQuery(25);
  const qualityQuery = useDataQualitySummaryQuery();
  const coverageQuery = useDataCoverageQuery();

  const triggerRun = useTriggerIngestionMutation();
  const triggerBackfill = useTriggerBackfillMutation();
  const retryRun = useRetryRunMutation();

  const [selectedSource, setSelectedSource] = useState<DataSourceSummary | null>(null);
  const [backfillTarget, setBackfillTarget] = useState<string | null>(null);
  const [backfillStart, setBackfillStart] = useState("2026-10-01");
  const [backfillEnd, setBackfillEnd] = useState("2026-10-31");
  const [expandedErrorRun, setExpandedErrorRun] = useState<IngestionRunRead | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [obsSourceFilter, setObsSourceFilter] = useState<string | undefined>(undefined);

  const observationsQuery = useObservationsQuery(obsSourceFilter, 15);

  const sources = sourcesQuery.data?.items ?? [];
  const runs = runsQuery.data?.items ?? [];
  const quality = qualityQuery.data;
  const coverage = coverageQuery.data?.items ?? [];

  const handleTriggerRun = async (sourceCode: string) => {
    setActionMessage(null);
    try {
      const res = await triggerRun.mutateAsync({ sourceCode });
      setActionMessage(`${res.message} (Job ${res.job_id.slice(0, 8)})`);
    } catch (err) {
      setActionMessage(
        err instanceof Error ? err.message : "Failed to enqueue ingestion run."
      );
    }
  };

  const handleConfirmBackfill = async () => {
    if (!backfillTarget) return;
    setActionMessage(null);
    try {
      const res = await triggerBackfill.mutateAsync({
        sourceCode: backfillTarget,
        start_date: backfillStart,
        end_date: backfillEnd,
      });
      setActionMessage(`${res.message} (Job ${res.job_id.slice(0, 8)})`);
      setBackfillTarget(null);
    } catch (err) {
      setActionMessage(
        err instanceof Error ? err.message : "Failed to enqueue backfill."
      );
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 border-b border-slate-800/80 pb-4 md:flex-row md:items-end">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="info" className="font-mono">
              MILESTONE 2 · DATA ACQUISITION
            </Badge>
            <Badge
              variant={sourcesQuery.data?.db_connected ? "online" : "warning"}
              className="font-mono"
            >
              {sourcesQuery.data?.db_connected
                ? "PostgreSQL Connected"
                : "Local Manifest Mode"}
            </Badge>
          </div>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-slate-100">
            SHADOWGDP Data Observatory
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Live ingestion status, raw asset preservation, validation quality,
            and historical coverage across NASA VIIRS, CEA, MoSPI, and Indian
            Ports.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            void sourcesQuery.refetch();
            void runsQuery.refetch();
            void qualityQuery.refetch();
            void coverageQuery.refetch();
          }}
        >
          <RefreshCw
            className={
              sourcesQuery.isFetching || runsQuery.isFetching
                ? "h-3.5 w-3.5 animate-spin"
                : "h-3.5 w-3.5"
            }
          />
          Refresh Telemetry
        </Button>
      </div>

      {actionMessage ? (
        <div
          role="status"
          className="rounded-md border border-sky-500/30 bg-sky-500/10 px-4 py-2.5 text-xs text-sky-200"
        >
          {actionMessage}
        </div>
      ) : null}

      {sourcesQuery.isError ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-md border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
          <span>
            {sourcesQuery.error instanceof Error
              ? sourcesQuery.error.message
              : "Unable to connect to Data Observatory API."}
          </span>
        </div>
      ) : null}

      {/* 17.1 Four Source Cards */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {sourcesQuery.isLoading
          ? Array.from({ length: 4 }).map((_, idx) => (
              <Card key={idx}>
                <CardContent className="p-4">
                  <Skeleton className="h-28 w-full" />
                </CardContent>
              </Card>
            ))
          : sources.map((src) => {
              const badge = getConnectionBadge(src.connection_status);
              return (
                <Card key={src.source_code} className="flex flex-col justify-between">
                  <CardHeader className="pb-2.5">
                    <CardTitle className="truncate text-[11px] text-slate-200">
                      {src.source_code.toUpperCase()}
                    </CardTitle>
                    <Badge variant={badge.variant}>{badge.label}</Badge>
                  </CardHeader>
                  <CardContent className="flex flex-1 flex-col justify-between space-y-3">
                    <div>
                      <div className="text-xs font-semibold text-slate-100">
                        {src.source_name}
                      </div>
                      <div className="mt-2 space-y-1 font-mono text-[11px] text-slate-400">
                        <div className="flex justify-between">
                          <span>Accepted:</span>
                          <span className="text-slate-200">
                            {src.accepted_observations}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span>Latest Period:</span>
                          <span className="text-slate-200">
                            {src.latest_reference_period ?? "—"}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span>Last Success:</span>
                          <span className="text-slate-200">
                            {src.last_successful_ingestion
                              ? formatUtcTimestamp(src.last_successful_ingestion).slice(0, 16)
                              : "Never"}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span>Quality:</span>
                          <span className="text-slate-200">{src.quality_status}</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-1.5 border-t border-slate-800/80 pt-3">
                      <Button
                        size="sm"
                        variant="default"
                        onClick={() => void handleTriggerRun(src.source_code)}
                        disabled={triggerRun.isPending}
                      >
                        <Play className="h-3 w-3" />
                        Run
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setBackfillTarget(src.source_code)}
                      >
                        <History className="h-3 w-3" />
                        Backfill
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          setSelectedSource(
                            selectedSource?.source_code === src.source_code ? null : src
                          )
                        }
                      >
                        Details
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
      </section>

      {/* Backfill Confirmation Panel */}
      {backfillTarget ? (
        <Card className="border-amber-500/40 bg-amber-950/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-amber-200">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
              Confirm Historical Backfill — {backfillTarget.toUpperCase()}
            </CardTitle>
            <Badge variant="warning">Confirmation Required</Badge>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div>
              <label className="block text-[11px] text-slate-400">Start Date</label>
              <input
                type="date"
                value={backfillStart}
                onChange={(e) => setBackfillStart(e.target.value)}
                className="mt-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-100"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400">End Date</label>
              <input
                type="date"
                value={backfillEnd}
                onChange={(e) => setBackfillEnd(e.target.value)}
                className="mt-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-100"
              />
            </div>
            <div className="flex gap-2">
              <Button size="sm" onClick={() => void handleConfirmBackfill()}>
                Confirm &amp; Enqueue Backfill
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setBackfillTarget(null)}
              >
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {/* 17.2 Source Detail Panel */}
      {selectedSource ? (
        <Card>
          <CardHeader>
            <CardTitle>{selectedSource.source_name} — Source Details</CardTitle>
            <Badge variant="info">{selectedSource.access_method}</Badge>
          </CardHeader>
          <CardContent className="grid gap-4 text-xs md:grid-cols-2">
            <div className="space-y-1.5">
              <div className="text-slate-400">Provider</div>
              <div className="text-slate-200">{selectedSource.provider}</div>
              <div className="pt-2 text-slate-400">Description &amp; License</div>
              <div className="text-slate-300">{selectedSource.description}</div>
              <div className="font-mono text-[11px] text-slate-400">
                {selectedSource.license_info}
              </div>
            </div>
            <div className="space-y-1.5 font-mono">
              <div className="flex justify-between border-b border-slate-800/70 py-1">
                <span className="text-slate-400">Datasets</span>
                <span className="text-slate-200">
                  {selectedSource.datasets.join(", ")}
                </span>
              </div>
              <div className="flex justify-between border-b border-slate-800/70 py-1">
                <span className="text-slate-400">Frequency</span>
                <span className="text-slate-200">
                  {selectedSource.expected_frequency}
                </span>
              </div>
              <div className="flex justify-between border-b border-slate-800/70 py-1">
                <span className="text-slate-400">Raw Snapshots Preserved</span>
                <span className="text-slate-200">{selectedSource.raw_file_count}</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Quarantined / Warnings</span>
                <span className="text-slate-200">
                  {selectedSource.quarantined_observations} / {selectedSource.warnings_count}
                </span>
              </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {/* 17.5 Data Quality Dashboard + Coverage */}
      <section className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Validation &amp; Data Quality Breakdown</CardTitle>
            <Badge variant="muted">Real Run Metrics</Badge>
          </CardHeader>
          <CardContent>
            {qualityQuery.isLoading ? (
              <Skeleton className="h-56 w-full" />
            ) : !quality || quality.by_source.length === 0 ? (
              <div className="flex h-56 flex-col items-center justify-center rounded-md border border-dashed border-slate-800 bg-slate-950/60 p-6 text-center">
                <Database className="h-7 w-7 text-slate-600" />
                <p className="mt-2 text-xs font-medium text-slate-300">
                  No ingestion quality records yet
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Trigger a source run above or via the `data_engine` CLI to
                  inspect real validation counts.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  {[
                    { label: "Accepted", val: quality.total_accepted },
                    { label: "Warnings", val: quality.total_warnings },
                    { label: "Quarantined", val: quality.total_quarantined },
                    { label: "Rejected", val: quality.total_rejected },
                    { label: "Duplicates", val: quality.total_duplicates_skipped },
                  ].map((stat) => (
                    <div
                      key={stat.label}
                      className="rounded border border-slate-800 bg-slate-950/60 p-2 text-center"
                    >
                      <div className="text-[10px] uppercase text-slate-400">
                        {stat.label}
                      </div>
                      <div className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
                        {stat.val}
                      </div>
                    </div>
                  ))}
                </div>
                <div className="h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={quality.by_source}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="source_code" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0f172a",
                          borderColor: "#334155",
                          fontSize: "12px",
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar dataKey="accepted" fill="#38bdf8" name="Accepted" />
                      <Bar dataKey="quarantined" fill="#f59e0b" name="Quarantined" />
                      <Bar dataKey="rejected" fill="#f43f5e" name="Rejected" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Observed Dataset Coverage</CardTitle>
            <Badge variant="info">{coverage.length} Datasets</Badge>
          </CardHeader>
          <CardContent>
            {coverage.length === 0 ? (
              <div className="rounded border border-dashed border-slate-800 p-4 text-xs text-slate-400">
                No observed periods persisted yet.
              </div>
            ) : (
              <div className="space-y-2.5">
                {coverage.map((item) => (
                  <div
                    key={`${item.source_code}:${item.dataset_code}`}
                    className="rounded border border-slate-800/80 bg-slate-950/60 p-2.5 font-mono text-[11px]"
                  >
                    <div className="flex items-center justify-between text-slate-200">
                      <span className="font-semibold">
                        {item.source_code}/{item.dataset_code}
                      </span>
                      <Badge variant="muted">{item.frequency}</Badge>
                    </div>
                    <div className="mt-1 text-slate-400">
                      {item.first_available_period ?? "—"} →{" "}
                      {item.latest_available_period ?? "—"} ·{" "}
                      {item.accepted_observations} obs
                    </div>
                    <div className="mt-1 truncate text-[10px] text-slate-500">
                      Geos: {item.geographic_coverage.join(", ")}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      {/* 17.3 Ingestion History Table */}
      <Card>
        <CardHeader>
          <CardTitle>Ingestion Activity History</CardTitle>
          <Badge variant="muted">{runs.length} Runs</Badge>
        </CardHeader>
        <CardContent>
          {runsQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : runs.length === 0 ? (
            <div className="rounded border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
              No ingestion runs recorded yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-[11px]">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Run ID</th>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2 pr-3">Dataset</th>
                    <th className="py-2 pr-3">Trigger</th>
                    <th className="py-2 pr-3">Started</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3 text-right">Accepted</th>
                    <th className="py-2 pr-3 text-right">Rejected</th>
                    <th className="py-2 pr-3 text-right">Duration</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {runs.map((run) => (
                    <tr key={run.id} className="text-slate-300">
                      <td className="py-2 pr-3">{run.id.slice(0, 8)}</td>
                      <td className="py-2 pr-3 text-sky-300">{run.source_code}</td>
                      <td className="py-2 pr-3">{run.dataset_code ?? "all"}</td>
                      <td className="py-2 pr-3">{run.trigger_type}</td>
                      <td className="py-2 pr-3">
                        {formatUtcTimestamp(run.started_at).slice(0, 19)}
                      </td>
                      <td className="py-2 pr-3">
                        <Badge variant={getRunBadge(run.status)}>{run.status}</Badge>
                      </td>
                      <td className="py-2 pr-3 text-right">{run.records_accepted}</td>
                      <td className="py-2 pr-3 text-right">{run.records_rejected}</td>
                      <td className="py-2 pr-3 text-right">
                        {run.duration_seconds != null ? `${run.duration_seconds}s` : "—"}
                      </td>
                      <td className="py-2 text-right">
                        <div className="flex justify-end gap-1">
                          {run.status === "failed" || run.status === "auth_required" ? (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => void retryRun.mutateAsync(run.id)}
                            >
                              <RotateCcw className="h-3 w-3" />
                              Retry
                            </Button>
                          ) : null}
                          {run.error_message ? (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() =>
                                setExpandedErrorRun(
                                  expandedErrorRun?.id === run.id ? null : run
                                )
                              }
                            >
                              Errors
                            </Button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {expandedErrorRun ? (
                <div className="mt-3 rounded border border-rose-500/30 bg-rose-950/20 p-3 font-mono text-xs text-rose-200">
                  <div className="font-semibold">
                    Error Details ({expandedErrorRun.source_code} · {expandedErrorRun.id.slice(0, 8)})
                  </div>
                  <p className="mt-1">{expandedErrorRun.error_message}</p>
                </div>
              ) : null}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Live Normalized Observations Sample */}
      <Card>
        <CardHeader className="flex-wrap">
          <CardTitle>
            Ingested Observations Sample (`/api/v1/observations`)
          </CardTitle>
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { label: "All", value: undefined },
              { label: "CEA", value: "cea" },
              { label: "MoSPI", value: "mospi" },
              { label: "Ports", value: "ports" },
              { label: "VIIRS", value: "nasa_viirs" },
            ].map((tab) => (
              <Button
                key={tab.label}
                size="sm"
                variant={obsSourceFilter === tab.value ? "default" : "outline"}
                onClick={() => setObsSourceFilter(tab.value)}
              >
                {tab.label}
              </Button>
            ))}
          </div>
        </CardHeader>
        <CardContent>
          {observationsQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : !observationsQuery.data || observationsQuery.data.items.length === 0 ? (
            <div className="rounded border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
              No normalized observations stored for this filter yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <div className="mb-2 font-mono text-[11px] text-slate-400">
                Showing {observationsQuery.data.items.length} of{" "}
                {observationsQuery.data.total} deduplicated observation(s)
              </div>
              <table className="w-full text-left font-mono text-[11px]">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2 pr-3">Geography</th>
                    <th className="py-2 pr-3">Metric</th>
                    <th className="py-2 pr-3">Period</th>
                    <th className="py-2 pr-3 text-right">Value</th>
                    <th className="py-2 pr-3">Unit</th>
                    <th className="py-2 pr-3">Vintage</th>
                    <th className="py-2">Quality</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {observationsQuery.data.items.map((obs) => (
                    <tr key={obs.id} className="text-slate-300">
                      <td className="py-2 pr-3 text-sky-300">{obs.source_code}</td>
                      <td className="py-2 pr-3">
                        {obs.geo_name}{" "}
                        <span className="text-slate-500">({obs.geo_code})</span>
                      </td>
                      <td className="py-2 pr-3">{obs.metric}</td>
                      <td className="py-2 pr-3">
                        {obs.period_start === obs.period_end
                          ? obs.period_start
                          : `${obs.period_start}..${obs.period_end}`}
                      </td>
                      <td className="py-2 pr-3 text-right text-slate-100">
                        {obs.value !== null ? obs.value.toLocaleString("en-IN", { maximumFractionDigits: 4 }) : "—"}
                      </td>
                      <td className="py-2 pr-3">{obs.unit}</td>
                      <td className="py-2 pr-3 text-slate-400">{obs.vintage}</td>
                      <td className="py-2">
                        <Badge
                          variant={
                            obs.quality_status === "ACCEPTED"
                              ? "online"
                              : "warning"
                          }
                        >
                          {obs.quality_status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
