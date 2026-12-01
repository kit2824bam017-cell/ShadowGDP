"use client";

import { AlertCircle } from "lucide-react";

import { MapPlaceholder } from "@/components/maps/map-placeholder";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useRegionsQuery } from "@/hooks/use-system-status";

export default function EconomicMapPage() {
  const regionsQuery = useRegionsQuery();

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 border-b border-slate-800/80 pb-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-lg font-semibold tracking-tight text-slate-100">
              Economic Map
            </h1>
            <Badge variant="muted">Not Seeded</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Geospatial economic intelligence for Tamil Nadu districts and all
            Indian states/UTs via PostGIS and MapLibre GL.
          </p>
        </div>
        <Badge variant="info" className="w-fit font-mono">
          Target: Milestone 3
        </Badge>
      </div>

      <MapPlaceholder
        title="India & Tamil Nadu Geospatial Viewport"
        regionsCount={regionsQuery.data?.total ?? null}
        seeded={regionsQuery.data?.seeded ?? false}
      />

      <Card>
        <CardHeader>
          <CardTitle>Geographical Units Registry (`/api/v1/regions`)</CardTitle>
          <Badge variant={regionsQuery.isError ? "offline" : "info"}>
            {regionsQuery.isLoading
              ? "Querying..."
              : regionsQuery.isError
                ? "Unavailable"
                : `${regionsQuery.data?.total ?? 0} Records`}
          </Badge>
        </CardHeader>
        <CardContent>
          {regionsQuery.isLoading ? (
            <Skeleton className="h-12 w-full" />
          ) : regionsQuery.isError ? (
            <div className="flex items-start gap-2 rounded-md border border-rose-500/20 bg-rose-500/10 p-3 text-xs text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>
                {regionsQuery.error instanceof Error
                  ? regionsQuery.error.message
                  : "Unable to query /api/v1/regions."}
              </span>
            </div>
          ) : (
            <p className="text-xs text-slate-300">
              {regionsQuery.data?.message}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
