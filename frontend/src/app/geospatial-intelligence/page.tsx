"use client";

import { useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileSearch,
  GitBranch,
  Layers,
  MapPin,
  Satellite,
  Search,
  ShieldAlert,
} from "lucide-react";

import { TamilNaduMap } from "@/components/maps/tamil-nadu-map";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useFeatureDefinitions,
  useFeatureLineage,
  useFeatureObservations,
  useFeatureQualitySummary,
  useGeographyBoundaries,
  useGeographyCoverage,
  useGeographyDistricts,
  useGeospatialRuns,
  useViirsDistrictAggregates,
} from "@/hooks/use-geospatial";
import type { FeatureObservationRead, GeoHierarchyItem } from "@/types/api";

function qualityBadgeVariant(
  status: string
): "online" | "warning" | "offline" | "muted" {
  if (status === "PASS" || status === "completed") return "online";
  if (status === "WARNING" || status === "queued" || status === "auth_required")
    return "warning";
  if (status === "FAIL" || status === "failed") return "offline";
  return "muted";
}

export default function GeospatialIntelligencePage() {
  const [selectedDistrictCode, setSelectedDistrictCode] = useState<
    string | null
  >(null);
  const [districtSearch, setDistrictSearch] = useState("");
  const [featureFilter, setFeatureFilter] = useState("");
  const [geoTypeFilter, setGeoTypeFilter] = useState("");
  const [frequencyFilter, setFrequencyFilter] = useState("");
  const [qualityFilter, setQualityFilter] = useState("");
  const [selectedObservationId, setSelectedObservationId] = useState<
    string | null
  >(null);

  const coverageQuery = useGeographyCoverage();
  const districtsQuery = useGeographyDistricts("IND-TN", districtSearch);
  const boundariesQuery = useGeographyBoundaries("district", "IND-TN");
  const viirsQuery = useViirsDistrictAggregates();
  const definitionsQuery = useFeatureDefinitions();
  const observationsQuery = useFeatureObservations({
    feature_code: featureFilter || undefined,
    geo_type: geoTypeFilter || undefined,
    frequency: frequencyFilter || undefined,
    quality_status: qualityFilter || undefined,
    limit: 100,
  });
  const qualitySummaryQuery = useFeatureQualitySummary();
  const runsQuery = useGeospatialRuns();
  const lineageQuery = useFeatureLineage(selectedObservationId);

  const selectedDistrict: GeoHierarchyItem | null = useMemo(() => {
    const items = districtsQuery.data?.items ?? [];
    if (selectedDistrictCode) {
      return items.find((d) => d.code === selectedDistrictCode) ?? null;
    }
    return items[0] ?? null;
  }, [districtsQuery.data, selectedDistrictCode]);

  const viirsByGeoCode = useMemo(() => {
    const lookup: Record<string, FeatureObservationRead> = {};
    for (const item of viirsQuery.data?.items ?? []) {
      if (!lookup[item.geo_code]) {
        lookup[item.geo_code] = item;
      }
    }
    return lookup;
  }, [viirsQuery.data]);

  const effectiveSelectedCode = selectedDistrict?.code ?? selectedDistrictCode;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Layers className="h-5 w-5 text-sky-400" />
            <h1 className="text-xl font-semibold tracking-tight text-slate-100">
              Geospatial Intelligence & Feature Engineering
            </h1>
            <Badge variant="info">Milestone 3</Badge>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Authoritative Tamil Nadu boundaries, VIIRS raster-to-district
            aggregation, temporal alignment, and lineage-tracked economic
            features.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {coverageQuery.data && (
            <Badge
              variant={coverageQuery.data.db_connected ? "online" : "warning"}
            >
              <Database className="mr-1.5 h-3 w-3" />
              {coverageQuery.data.db_connected
                ? "PostgreSQL + PostGIS Connected"
                : "Local Processed Storage Active"}
            </Badge>
          )}
        </div>
      </div>

      {/* Coverage KPI Summary */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Administrative Boundaries
            </CardTitle>
          </CardHeader>
          <CardContent>
            {coverageQuery.isLoading ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="text-2xl font-semibold text-slate-100">
                  {coverageQuery.data?.tamil_nadu_districts ?? 0} TN Districts
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  {coverageQuery.data?.countries ?? 0} Country •{" "}
                  {coverageQuery.data?.states ?? 0} State/UTs
                </p>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Registered Feature Specs
            </CardTitle>
          </CardHeader>
          <CardContent>
            {definitionsQuery.isLoading ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="text-2xl font-semibold text-slate-100">
                  {definitionsQuery.data?.length ?? 0} Features
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  Versioned registry (v1.0.0) across VIIRS, CEA, Ports, MoSPI
                </p>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Feature Observations & Quality
            </CardTitle>
          </CardHeader>
          <CardContent>
            {qualitySummaryQuery.isLoading ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="text-2xl font-semibold text-slate-100">
                  {qualitySummaryQuery.data?.total_observations ?? 0} Computed
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  {qualitySummaryQuery.data?.pass_count ?? 0} PASS •{" "}
                  {qualitySummaryQuery.data?.warning_count ?? 0} WARN •{" "}
                  {qualitySummaryQuery.data?.fail_count ?? 0} FAIL
                </p>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-slate-400">
              VIIRS Nighttime Lights Status
            </CardTitle>
          </CardHeader>
          <CardContent>
            {viirsQuery.isLoading ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="flex items-center gap-2">
                  <span className="text-lg font-semibold text-slate-100">
                    {viirsQuery.data?.status ?? "UNKNOWN"}
                  </span>
                  <Badge
                    variant={
                      viirsQuery.data?.status === "AVAILABLE"
                        ? "online"
                        : "warning"
                    }
                  >
                    {viirsQuery.data?.valid_observations ?? 0} Districts
                  </Badge>
                </div>
                <p className="mt-1 truncate text-xs text-slate-400">
                  {viirsQuery.data?.reason ??
                    "District radiance aggregates ready"}
                </p>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {(boundariesQuery.isError ||
        observationsQuery.isError ||
        definitionsQuery.isError) && (
        <Card className="border-rose-900/60 bg-rose-950/20">
          <CardContent className="flex items-center gap-3 py-4 text-sm text-rose-200">
            <AlertCircle className="h-5 w-5 shrink-0 text-rose-400" />
            <div>
              Failed to reach geospatial backend endpoints. Ensure the FastAPI
              server is running at the configured API base URL.
            </div>
          </CardContent>
        </Card>
      )}

      {/* Panel 1 & 2: Geographic Explorer + District Inspector & VIIRS Panel */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">
                1. Tamil Nadu Geographic Boundary Explorer
              </CardTitle>
              <p className="text-xs text-slate-400">
                Source:{" "}
                {coverageQuery.data?.boundary_source ??
                  "geoBoundaries (DataMeet / LGD)"}
                {coverageQuery.data?.boundary_vintage
                  ? ` • Vintage ${coverageQuery.data.boundary_vintage}`
                  : ""}
              </p>
            </div>
            <div className="relative w-full sm:w-64">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="search"
                value={districtSearch}
                onChange={(e) => setDistrictSearch(e.target.value)}
                placeholder="Search Tamil Nadu district..."
                aria-label="Search Tamil Nadu district"
                className="w-full rounded-md border border-slate-700 bg-slate-900 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </CardHeader>
          <CardContent>
            {boundariesQuery.isLoading ? (
              <Skeleton className="h-[440px] w-full" />
            ) : (
              <TamilNaduMap
                features={boundariesQuery.data?.features ?? []}
                selectedCode={effectiveSelectedCode}
                onSelectDistrict={(code) => setSelectedDistrictCode(code)}
                viirsByGeoCode={viirsByGeoCode}
                searchFilter={districtSearch}
              />
            )}
          </CardContent>
        </Card>

        <div className="space-y-6 lg:col-span-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <MapPin className="h-4 w-4 text-sky-400" />
                Selected Boundary Metadata
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {districtsQuery.isLoading ? (
                <Skeleton className="h-32 w-full" />
              ) : selectedDistrict ? (
                <>
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="text-base font-semibold text-slate-100">
                      {selectedDistrict.name}
                    </span>
                    <Badge variant="info">{selectedDistrict.level}</Badge>
                  </div>
                  <dl className="grid grid-cols-2 gap-y-2">
                    <dt className="text-slate-400">Code</dt>
                    <dd className="font-mono text-slate-200">
                      {selectedDistrict.code}
                    </dd>
                    <dt className="text-slate-400">State / Country</dt>
                    <dd className="text-slate-200">
                      {selectedDistrict.state_code ?? "IND-TN"} /{" "}
                      {selectedDistrict.country_code ?? "IND"}
                    </dd>
                    <dt className="text-slate-400">Area (EPSG:6933)</dt>
                    <dd className="text-slate-200">
                      {selectedDistrict.area_sq_km !== null
                        ? `${selectedDistrict.area_sq_km.toLocaleString()} km²`
                        : "N/A"}
                    </dd>
                    <dt className="text-slate-400">Centroid (Lon, Lat)</dt>
                    <dd className="font-mono text-slate-200">
                      {selectedDistrict.centroid
                        ? `${selectedDistrict.centroid[0].toFixed(3)}, ${selectedDistrict.centroid[1].toFixed(3)}`
                        : "N/A"}
                    </dd>
                    <dt className="text-slate-400">Vintage / Version</dt>
                    <dd className="text-slate-200">
                      {selectedDistrict.boundary_vintage ?? "2021"} (
                      {selectedDistrict.boundary_version ?? "v1"})
                    </dd>
                  </dl>
                  {(districtsQuery.data?.items?.length ?? 0) > 0 && (
                    <div className="pt-2">
                      <label
                        htmlFor="district-picker"
                        className="mb-1 block text-[11px] text-slate-400"
                      >
                        Quick District Select (
                        {districtsQuery.data?.items.length ?? 0})
                      </label>
                      <select
                        id="district-picker"
                        value={effectiveSelectedCode ?? ""}
                        onChange={(e) => setSelectedDistrictCode(e.target.value)}
                        className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                      >
                        {districtsQuery.data?.items.map((d) => (
                          <option key={d.code} value={d.code}>
                            {d.name} ({d.code})
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-slate-400">
                  No matching Tamil Nadu district boundaries found.
                </p>
              )}
            </CardContent>
          </Card>

          {/* Panel 2: VIIRS Nighttime Lights Analysis */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Satellite className="h-4 w-4 text-amber-400" />
                2. VIIRS District Analysis
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {viirsQuery.data?.status === "AVAILABLE" ? (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Valid District Extracts</span>
                    <span className="font-mono font-semibold text-emerald-300">
                      {viirsQuery.data.valid_observations} /{" "}
                      {viirsQuery.data.total_district_observations}
                    </span>
                  </div>
                  <p className="text-slate-400">
                    Filtered using VNP46A2 Mandatory Quality Flag ≤ 1, Cloud
                    Mask = Confident Clear, Snow Flag = 0.
                  </p>
                </div>
              ) : (
                <div className="rounded-md border border-amber-800/60 bg-amber-950/30 p-3 text-amber-200">
                  <div className="flex items-center gap-2 font-medium">
                    <ShieldAlert className="h-4 w-4 shrink-0 text-amber-400" />
                    Real Earth Engine VIIRS Data Not Yet Extracted
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-amber-200/80">
                    {viirsQuery.data?.reason ??
                      "Google Earth Engine credentials are required to export real NASA VNP46A2 nighttime-light GeoTIFF rasters."}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Panel 3: Filterable Feature Explorer */}
      <Card>
        <CardHeader className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">
                3. Engineered Feature Explorer
              </CardTitle>
              <p className="text-xs text-slate-400">
                Real CEA, Major Port, MoSPI, and VIIRS features preserving native
                geographic and temporal granularity. Click Inspect Lineage to
                trace provenance.
              </p>
            </div>
            <Badge variant="muted">
              Showing {observationsQuery.data?.items.length ?? 0} of{" "}
              {observationsQuery.data?.total ?? 0}
            </Badge>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <select
              aria-label="Filter by feature definition"
              value={featureFilter}
              onChange={(e) => setFeatureFilter(e.target.value)}
              className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="">All Features</option>
              {(definitionsQuery.data ?? []).map((fd) => (
                <option key={fd.feature_code} value={fd.feature_code}>
                  {fd.feature_code} ({fd.source_dataset})
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by geographic level"
              value={geoTypeFilter}
              onChange={(e) => setGeoTypeFilter(e.target.value)}
              className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="">All Geo Levels</option>
              <option value="district">District</option>
              <option value="state">State</option>
              <option value="country">Country</option>
              <option value="port">Port</option>
              <option value="power_station">Power Station</option>
            </select>

            <select
              aria-label="Filter by frequency"
              value={frequencyFilter}
              onChange={(e) => setFrequencyFilter(e.target.value)}
              className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="">All Frequencies</option>
              <option value="daily">Daily</option>
              <option value="monthly">Monthly</option>
              <option value="quarterly">Quarterly</option>
            </select>

            <select
              aria-label="Filter by quality status"
              value={qualityFilter}
              onChange={(e) => setQualityFilter(e.target.value)}
              className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="">All Quality Statuses</option>
              <option value="PASS">PASS</option>
              <option value="WARNING">WARNING</option>
              <option value="FAIL">FAIL</option>
            </select>
          </div>
        </CardHeader>
        <CardContent>
          {observationsQuery.isLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : (observationsQuery.data?.items.length ?? 0) === 0 ? (
            <div className="rounded border border-dashed border-slate-700 p-6 text-center text-xs text-slate-400">
              No engineered feature observations matched the active filters.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Feature</th>
                    <th className="py-2 pr-3">Geography</th>
                    <th className="py-2 pr-3">Period</th>
                    <th className="py-2 pr-3">Freq</th>
                    <th className="py-2 pr-3 text-right">Value</th>
                    <th className="py-2 pr-3">Quality</th>
                    <th className="py-2 text-right">Provenance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {observationsQuery.data?.items.slice(0, 30).map((obs) => (
                    <tr key={obs.id} className="hover:bg-slate-900/50">
                      <td className="py-2 pr-3 font-mono text-sky-300">
                        {obs.feature_code}
                      </td>
                      <td className="py-2 pr-3">
                        <div className="text-slate-100">{obs.geo_name}</div>
                        <div className="text-[10px] text-slate-500">
                          {obs.geo_code} ({obs.geo_type})
                        </div>
                      </td>
                      <td className="py-2 pr-3 font-mono text-slate-300">
                        {obs.aligned_period}
                      </td>
                      <td className="py-2 pr-3 text-slate-400">
                        {obs.original_frequency}
                      </td>
                      <td className="py-2 pr-3 text-right font-mono text-slate-100">
                        {obs.value !== null && obs.value !== undefined
                          ? `${obs.value.toLocaleString(undefined, { maximumFractionDigits: 3 })} ${obs.unit}`
                          : "MISSING"}
                      </td>
                      <td className="py-2 pr-3">
                        <Badge variant={qualityBadgeVariant(obs.quality_status)}>
                          {obs.quality_status}
                        </Badge>
                      </td>
                      <td className="py-2 text-right">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => setSelectedObservationId(obs.id)}
                        >
                          <GitBranch className="mr-1 h-3.5 w-3.5" />
                          Lineage
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {selectedObservationId && (
            <div className="mt-4 rounded-lg border border-sky-800/60 bg-slate-950/90 p-4 text-xs">
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <div className="flex items-center gap-2 font-semibold text-sky-300">
                  <FileSearch className="h-4 w-4" />
                  Feature Lineage Inspector ({selectedObservationId})
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedObservationId(null)}
                >
                  Close
                </Button>
              </div>
              {lineageQuery.isLoading ? (
                <Skeleton className="mt-3 h-20 w-full" />
              ) : lineageQuery.data ? (
                <div className="mt-3 grid gap-4 md:grid-cols-2">
                  <div className="space-y-1.5">
                    <div className="font-medium text-slate-200">
                      Transformation & Source Provenance
                    </div>
                    <p className="text-slate-400">
                      Dataset:{" "}
                      <span className="font-mono text-slate-200">
                        {lineageQuery.data.lineage.source_dataset ?? "N/A"}
                      </span>
                    </p>
                    <p className="text-slate-400">
                      Transformation Version:{" "}
                      <span className="font-mono text-slate-200">
                        {lineageQuery.data.lineage.transformation_version ??
                          "1.0.0"}
                      </span>
                    </p>
                    <p className="text-slate-400">
                      Source Observations:{" "}
                      <span className="font-mono text-slate-300">
                        {(lineageQuery.data.lineage.source_observation_ids ?? [])
                          .slice(0, 3)
                          .join(", ") || "None"}
                      </span>
                    </p>
                    <p className="text-slate-400">
                      Steps:{" "}
                      <span className="text-slate-300">
                        {(
                          lineageQuery.data.lineage.transformation_steps ?? []
                        ).join(" -> ") || "Direct projection"}
                      </span>
                    </p>
                  </div>
                  <div className="space-y-1.5">
                    <div className="font-medium text-slate-200">
                      Feature Quality Checks (
                      {lineageQuery.data.quality_checks.length})
                    </div>
                    {lineageQuery.data.quality_checks.length === 0 ? (
                      <p className="text-slate-400">
                        All validation thresholds passed without warnings.
                      </p>
                    ) : (
                      <ul className="space-y-1">
                        {lineageQuery.data.quality_checks.map((chk, idx) => (
                          <li
                            key={`${chk.check_name}-${idx}`}
                            className="flex items-center justify-between rounded bg-slate-900 px-2 py-1"
                          >
                            <span className="font-mono text-slate-300">
                              {chk.check_name}
                            </span>
                            <Badge variant={qualityBadgeVariant(chk.status)}>
                              {chk.status} ({chk.severity})
                            </Badge>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              ) : (
                <p className="mt-2 text-slate-400">
                  Lineage record unavailable for this observation.
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Panel 4 & 5: Quality Summary by Feature & Geospatial Processing Monitor */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              4. Feature Quality Breakdown
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(qualitySummaryQuery.data?.by_feature ?? []).length === 0 ? (
              <p className="text-slate-400">No quality statistics available.</p>
            ) : (
              qualitySummaryQuery.data?.by_feature.map((b) => (
                <div
                  key={b.feature_code}
                  className="flex items-center justify-between rounded border border-slate-800 bg-slate-950/60 px-3 py-2"
                >
                  <div>
                    <div className="font-mono text-slate-200">
                      {b.feature_code}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {b.total} observations
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge variant="online">{b.PASS} PASS</Badge>
                    {b.WARNING > 0 && (
                      <Badge variant="warning">{b.WARNING} WARN</Badge>
                    )}
                    {b.FAIL > 0 && <Badge variant="offline">{b.FAIL} FAIL</Badge>}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              5. Geospatial & Feature Processing Runs
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {runsQuery.isLoading ? (
              <Skeleton className="h-32 w-full" />
            ) : (runsQuery.data?.items.length ?? 0) === 0 ? (
              <p className="text-slate-400">
                No geospatial processing runs recorded yet.
              </p>
            ) : (
              runsQuery.data?.items.slice(0, 8).map((run) => (
                <div
                  key={run.id}
                  className="flex items-center justify-between rounded border border-slate-800 bg-slate-950/60 px-3 py-2"
                >
                  <div>
                    <div className="font-medium text-slate-200">
                      {run.processing_type}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {run.source_dataset} •{" "}
                      {new Date(run.started_at).toLocaleString()}
                    </div>
                  </div>
                  <Badge variant={qualityBadgeVariant(run.status)}>
                    {run.status}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
