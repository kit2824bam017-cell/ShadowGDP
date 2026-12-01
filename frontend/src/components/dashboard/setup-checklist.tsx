import { CheckCircle2, CircleDashed } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { SetupProgressItem } from "@/types/api";

interface SetupChecklistProps {
  items?: SetupProgressItem[];
  loading: boolean;
  offline: boolean;
}

export function SetupChecklist({
  items,
  loading,
  offline,
}: SetupChecklistProps) {
  const completedCount = items?.filter((i) => i.completed).length ?? 0;
  const totalCount = items?.length ?? 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Initial Setup Progress</CardTitle>
        {loading ? (
          <Skeleton className="h-5 w-16" />
        ) : offline ? (
          <Badge variant="offline">Backend Offline</Badge>
        ) : (
          <Badge
            variant={completedCount === totalCount && totalCount > 0 ? "online" : "warning"}
          >
            {completedCount}/{totalCount} Ready
          </Badge>
        )}
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-2.5">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : offline || !items ? (
          <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-400">
            Connect the FastAPI backend to evaluate PostgreSQL, PostGIS, and
            schema migration readiness in real time.
          </div>
        ) : (
          <ul className="space-y-2.5">
            {items.map((item) => (
              <li
                key={item.key}
                className="flex items-start gap-2.5 rounded-md border border-slate-800/80 bg-slate-950/40 p-2.5"
              >
                {item.completed ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                ) : (
                  <CircleDashed className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                )}
                <div className="min-w-0">
                  <div className="text-xs font-medium text-slate-200">
                    {item.label}
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">
                    {item.detail}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
