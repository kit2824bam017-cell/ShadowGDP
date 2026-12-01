import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export type StatusTone = "online" | "offline" | "warning" | "info" | "muted";

interface StatusCardProps {
  title: string;
  value: string;
  badgeLabel: string;
  tone: StatusTone;
  detail: string;
  meta?: string;
  icon: ReactNode;
  loading?: boolean;
}

export function StatusCard({
  title,
  value,
  badgeLabel,
  tone,
  detail,
  meta,
  icon,
  loading = false,
}: StatusCardProps) {
  return (
    <Card>
      <CardHeader className="pb-2.5">
        <CardTitle className="flex items-center gap-2 text-[11px] text-slate-400">
          {icon}
          <span>{title}</span>
        </CardTitle>
        <Badge variant={tone}>{badgeLabel}</Badge>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-2">
            <Skeleton className="h-6 w-32" />
            <Skeleton className="h-3.5 w-full" />
          </div>
        ) : (
          <>
            <div className="font-mono text-lg font-semibold text-slate-100">
              {value}
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              {detail}
            </p>
            {meta ? (
              <div className="mt-2 border-t border-slate-800/70 pt-2 font-mono text-[11px] text-slate-500">
                {meta}
              </div>
            ) : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
