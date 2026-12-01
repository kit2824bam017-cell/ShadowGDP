import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { IntelligenceModuleStatus } from "@/types/api";

interface ModuleStatusListProps {
  modules?: IntelligenceModuleStatus[];
  loading: boolean;
  offline: boolean;
}

const FALLBACK_MODULES: IntelligenceModuleStatus[] = [
  {
    key: "data_integration",
    name: "Data Integration",
    status: "not_configured",
    label: "Not configured",
    detail: "Connectors for NASA VIIRS, CEA, MoSPI, and Ports are scheduled for Milestone 2.",
    target_milestone: "Milestone 2",
  },
  {
    key: "seai",
    name: "Shadow Economic Activity Index (SEAI)",
    status: "awaiting_data",
    label: "Awaiting data",
    detail: "Composite index engine activates once normalized regional signals are ingested.",
    target_milestone: "Milestone 4",
  },
  {
    key: "nowcasting",
    name: "GDP & GVA Nowcasting",
    status: "not_available",
    label: "Not available",
    detail: "Statistical baselines and dynamic factor models will be trained in Milestone 5.",
    target_milestone: "Milestone 5",
  },
  {
    key: "forecasting",
    name: "Predictive Forecasting",
    status: "not_initialized",
    label: "Not initialized",
    detail: "Horizon forecasting and uncertainty calibration begin in Milestone 5–6.",
    target_milestone: "Milestone 5–6",
  },
  {
    key: "anomaly_detection",
    name: "Anomaly Detection",
    status: "not_initialized",
    label: "Not initialized",
    detail: "Change-point and Isolation Forest detectors activate in Milestone 6.",
    target_milestone: "Milestone 6",
  },
];

function getModuleBadgeVariant(status: IntelligenceModuleStatus["status"]) {
  if (status === "ready") return "online" as const;
  if (status === "awaiting_data") return "warning" as const;
  return "muted" as const;
}

export function ModuleStatusList({
  modules,
  loading,
  offline,
}: ModuleStatusListProps) {
  const rows = modules ?? FALLBACK_MODULES;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Economic Intelligence Modules Status</CardTitle>
        <Badge variant={offline ? "warning" : "info"}>
          {offline ? "Local Blueprint" : "Live Registry"}
        </Badge>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-3">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : (
          <div className="divide-y divide-slate-800/70">
            {rows.map((mod) => (
              <div
                key={mod.key}
                className="flex flex-col justify-between gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-slate-200">
                      {mod.name}
                    </span>
                    <span className="font-mono text-[10px] text-slate-500">
                      {mod.target_milestone}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-400">{mod.detail}</p>
                </div>
                <Badge
                  variant={getModuleBadgeVariant(mod.status)}
                  className="w-fit shrink-0"
                >
                  {mod.label}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
