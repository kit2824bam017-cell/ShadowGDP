import { Globe2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface MapPlaceholderProps {
  title: string;
  regionsCount: number | null;
  seeded: boolean;
}

export function MapPlaceholder({
  title,
  regionsCount,
  seeded,
}: MapPlaceholderProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <Badge variant={seeded ? "online" : "muted"}>
          {seeded ? `${regionsCount ?? 0} Geometries` : "Boundaries Not Seeded"}
        </Badge>
      </CardHeader>
      <CardContent>
        <div className="flex h-80 flex-col items-center justify-center rounded-md border border-dashed border-slate-800 bg-[#070c18] p-6 text-center">
          <Globe2 className="h-10 w-10 text-slate-600" />
          <p className="mt-3 text-sm font-medium text-slate-200">
            MapLibre GL Spatial Canvas Ready
          </p>
          <p className="mt-1 max-w-lg text-xs text-slate-400">
            PostGIS geometry storage (`geo_units.boundary`, SRID 4326) is
            provisioned. Official Tamil Nadu district and Indian state
            boundaries will be ingested and rendered in Milestone 3.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
