import { Info } from "lucide-react";

import { ChartPlaceholder } from "@/components/charts/chart-placeholder";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface ModulePlaceholderPageProps {
  title: string;
  subtitle: string;
  statusLabel: string;
  milestone: string;
  scopeNote: string;
  plannedCapabilities: string[];
}

export function ModulePlaceholderPage({
  title,
  subtitle,
  statusLabel,
  milestone,
  scopeNote,
  plannedCapabilities,
}: ModulePlaceholderPageProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 border-b border-slate-800/80 pb-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-lg font-semibold tracking-tight text-slate-100">
              {title}
            </h1>
            <Badge variant="muted">{statusLabel}</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-400">{subtitle}</p>
        </div>
        <Badge variant="info" className="w-fit font-mono">
          Target: {milestone}
        </Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Module Status</CardTitle>
          <span className="font-mono text-[11px] text-slate-400">
            Milestone 1 Foundation
          </span>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-start gap-2.5 rounded-md border border-slate-800 bg-slate-900/60 p-3 text-xs text-slate-300">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
            <p>{scopeNote}</p>
          </div>
          <div>
            <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Scheduled Capabilities
            </h2>
            <ul className="grid gap-2 sm:grid-cols-2">
              {plannedCapabilities.map((item) => (
                <li
                  key={item}
                  className="rounded border border-slate-800/80 bg-slate-950/50 px-3 py-2 text-xs text-slate-300"
                >
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </CardContent>
      </Card>

      <ChartPlaceholder
        title={`${title} Visualization Area`}
        description="Real statistical series and model outputs will render here once verified data ingestion and model training run in later milestones."
        milestone={milestone}
      />
    </div>
  );
}
