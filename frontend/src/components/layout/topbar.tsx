"use client";

import { Bell, Menu, RefreshCw, ShieldCheck, User } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useHealthQuery, useSystemStatusQuery } from "@/hooks/use-system-status";

interface TopbarProps {
  onOpenMobileMenu: () => void;
}

export function Topbar({ onOpenMobileMenu }: TopbarProps) {
  const healthQuery = useHealthQuery();
  const statusQuery = useSystemStatusQuery();

  const environment =
    healthQuery.data?.environment ??
    process.env.NEXT_PUBLIC_APP_ENV ??
    "development";

  const isChecking = healthQuery.isLoading;
  const isOnline = healthQuery.isSuccess && healthQuery.data.status === "ok";
  const eventCount = statusQuery.data?.recent_events.length ?? 0;

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-800/80 bg-[#090f1e]/95 px-4 lg:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-md border border-slate-800 p-1.5 text-slate-300 hover:bg-slate-800 lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2 lg:hidden">
          <img
            src="/shadowgdp-mark.svg"
            alt="SHADOWGDP"
            className="h-6 w-6"
          />
          <span className="font-mono text-xs font-semibold tracking-widest text-slate-100">
            SHADOWGDP
          </span>
        </div>

        <div className="hidden items-center gap-2 sm:flex">
          <span className="text-[11px] uppercase tracking-wider text-slate-500">
            Environment
          </span>
          <Badge variant="info" className="font-mono">
            {environment}
          </Badge>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        <div
          className="flex items-center gap-2 rounded-md border border-slate-800 bg-slate-900/70 px-2.5 py-1"
          data-testid="api-connectivity-indicator"
        >
          <span
            className={
              isChecking
                ? "h-2 w-2 animate-pulse rounded-full bg-amber-400"
                : isOnline
                  ? "h-2 w-2 rounded-full bg-emerald-400"
                  : "h-2 w-2 rounded-full bg-rose-500"
            }
          />
          <span className="text-xs font-medium text-slate-200">
            {isChecking
              ? "Checking API..."
              : isOnline
                ? "API Online"
                : "API Offline"}
          </span>
          {healthQuery.data?.version ? (
            <span className="hidden font-mono text-[11px] text-slate-400 sm:inline">
              v{healthQuery.data.version}
            </span>
          ) : null}
        </div>

        <Button
          variant="ghost"
          size="icon"
          title="Refresh system telemetry"
          aria-label="Refresh system telemetry"
          onClick={() => {
            void healthQuery.refetch();
            void statusQuery.refetch();
          }}
        >
          <RefreshCw
            className={
              healthQuery.isFetching || statusQuery.isFetching
                ? "h-4 w-4 animate-spin text-sky-400"
                : "h-4 w-4 text-slate-400"
            }
          />
        </Button>

        <div
          className="relative flex h-8 w-8 items-center justify-center rounded-md border border-slate-800 bg-slate-900/70 text-slate-300"
          title={`${eventCount} recorded runtime event(s)`}
          aria-label={`Notifications (${eventCount} events)`}
        >
          <Bell className="h-4 w-4" />
          {eventCount > 0 ? (
            <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-sky-500 px-1 font-mono text-[10px] font-semibold text-slate-950">
              {eventCount}
            </span>
          ) : null}
        </div>

        <div className="hidden items-center gap-2 rounded-md border border-slate-800 bg-slate-900/70 px-2.5 py-1 md:flex">
          <User className="h-3.5 w-3.5 text-slate-400" />
          <span className="text-xs text-slate-300">Analyst Terminal</span>
          <ShieldCheck className="h-3.5 w-3.5 text-sky-400" />
        </div>
      </div>
    </header>
  );
}
