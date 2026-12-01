import { Terminal } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatUtcTimestamp } from "@/lib/utils";
import type { SystemEvent } from "@/types/api";

interface EventsFeedProps {
  events?: SystemEvent[];
  loading: boolean;
  offline: boolean;
}

export function EventsFeed({ events, loading, offline }: EventsFeedProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Terminal className="h-3.5 w-3.5 text-sky-400" />
          <span>Recent System Events</span>
        </CardTitle>
        <Badge variant="muted">{events?.length ?? 0} Recorded</Badge>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-2">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        ) : offline ? (
          <div className="rounded-md border border-rose-500/20 bg-rose-500/5 p-3 text-xs text-rose-200">
            Backend telemetry stream is unreachable. Start FastAPI on the
            configured API base URL to inspect live runtime events.
          </div>
        ) : !events || events.length === 0 ? (
          <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-400">
            No runtime events recorded yet in this session.
          </div>
        ) : (
          <div className="space-y-2 font-mono text-xs">
            {events.map((event) => (
              <div
                key={event.id}
                className="flex flex-col gap-1 rounded border border-slate-800/80 bg-slate-950/60 px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-center gap-2">
                  <Badge
                    variant={
                      event.level === "error"
                        ? "offline"
                        : event.level === "warning"
                          ? "warning"
                          : "info"
                    }
                  >
                    {event.source}
                  </Badge>
                  <span className="font-sans text-xs text-slate-200">
                    {event.message}
                  </span>
                </div>
                <span className="shrink-0 text-[11px] text-slate-500">
                  {formatUtcTimestamp(event.timestamp)}
                </span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
