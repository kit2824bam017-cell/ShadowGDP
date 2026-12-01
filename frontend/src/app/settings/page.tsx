"use client";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useSystemComponentsQuery,
  useSystemStatusQuery,
} from "@/hooks/use-system-status";
import { API_BASE_URL } from "@/lib/api";

export default function SettingsPage() {
  const statusQuery = useSystemStatusQuery();
  const componentsQuery = useSystemComponentsQuery();

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-800/80 pb-4">
        <h1 className="text-lg font-semibold tracking-tight text-slate-100">
          Platform Settings & Diagnostics
        </h1>
        <p className="mt-1 text-xs text-slate-400">
          Runtime configuration, API endpoint connectivity, and subsystem
          inventory.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Frontend Environment</CardTitle>
            <Badge variant="info">Client Runtime</Badge>
          </CardHeader>
          <CardContent className="space-y-2 font-mono text-xs">
            <div className="flex justify-between border-b border-slate-800/70 py-1.5">
              <span className="text-slate-400">API Base URL</span>
              <span className="text-slate-200">{API_BASE_URL}</span>
            </div>
            <div className="flex justify-between border-b border-slate-800/70 py-1.5">
              <span className="text-slate-400">Environment</span>
              <span className="text-slate-200">
                {statusQuery.data?.environment ??
                  process.env.NEXT_PUBLIC_APP_ENV ??
                  "development"}
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-400">Version</span>
              <span className="text-slate-200">
                {statusQuery.data?.version ??
                  process.env.NEXT_PUBLIC_APP_VERSION ??
                  "0.1.0"}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>PostgreSQL & PostGIS Extensions</CardTitle>
            <Badge
              variant={
                statusQuery.data?.database.connected ? "online" : "offline"
              }
            >
              {statusQuery.data?.database.connected
                ? "Connected"
                : "Disconnected"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2 font-mono text-xs">
            {statusQuery.isLoading ? (
              <Skeleton className="h-20 w-full" />
            ) : (
              <>
                <div className="flex justify-between border-b border-slate-800/70 py-1.5">
                  <span className="text-slate-400">PostGIS</span>
                  <span className="text-slate-200">
                    {statusQuery.data?.database.postgis_enabled
                      ? statusQuery.data.database.postgis_version ?? "Enabled"
                      : "Unavailable"}
                  </span>
                </div>
                <div className="flex justify-between border-b border-slate-800/70 py-1.5">
                  <span className="text-slate-400">pgcrypto</span>
                  <span className="text-slate-200">
                    {statusQuery.data?.database.pgcrypto_enabled
                      ? "Enabled"
                      : "Unavailable"}
                  </span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-slate-400">Migrated Tables</span>
                  <span className="text-slate-200">
                    {statusQuery.data?.database.tables_present.length ?? 0}/6
                  </span>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Monorepo Subsystems</CardTitle>
          <Badge variant="muted">
            {componentsQuery.data?.milestone ?? "Milestone 1"}
          </Badge>
        </CardHeader>
        <CardContent>
          {componentsQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : componentsQuery.isError ? (
            <p className="text-xs text-rose-300">
              Unable to retrieve component inventory while backend API is
              offline.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {componentsQuery.data?.components.map((comp) => (
                <div
                  key={comp.id}
                  className="rounded-md border border-slate-800 bg-slate-950/60 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-200">
                      {comp.name}
                    </span>
                    <Badge variant="info">{comp.status}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">
                    {comp.description}
                  </p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
