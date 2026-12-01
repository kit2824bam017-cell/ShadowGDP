"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Compass, Layers, Maximize2, ZoomIn, ZoomOut } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type {
  BoundaryGeoJsonFeature,
  FeatureObservationRead,
} from "@/types/api";

interface TamilNaduMapProps {
  features: BoundaryGeoJsonFeature[];
  selectedCode: string | null;
  onSelectDistrict: (code: string) => void;
  viirsByGeoCode?: Record<string, FeatureObservationRead>;
  searchFilter?: string;
}

interface BBox {
  minLon: number;
  maxLon: number;
  minLat: number;
  maxLat: number;
}

function extractRings(
  geometry: BoundaryGeoJsonFeature["geometry"]
): number[][][] {
  if (geometry.type === "Polygon") {
    return geometry.coordinates as number[][][];
  }
  const multi = geometry.coordinates as number[][][][];
  const rings: number[][][] = [];
  for (const poly of multi) {
    for (const ring of poly) {
      rings.push(ring);
    }
  }
  return rings;
}

function computeBBox(features: BoundaryGeoJsonFeature[]): BBox {
  let minLon = 180;
  let maxLon = -180;
  let minLat = 90;
  let maxLat = -90;
  for (const feat of features) {
    for (const ring of extractRings(feat.geometry)) {
      for (const pt of ring) {
        if (pt[0] < minLon) minLon = pt[0];
        if (pt[0] > maxLon) maxLon = pt[0];
        if (pt[1] < minLat) minLat = pt[1];
        if (pt[1] > maxLat) maxLat = pt[1];
      }
    }
  }
  if (minLon >= maxLon || minLat >= maxLat) {
    return { minLon: 76.0, maxLon: 80.5, minLat: 8.0, maxLat: 13.6 };
  }
  return { minLon, maxLon, minLat, maxLat };
}

function ringToPath(
  rings: number[][][],
  bbox: BBox,
  width: number,
  height: number,
  padding = 24
): string {
  const lonSpan = Math.max(bbox.maxLon - bbox.minLon, 0.01);
  const latSpan = Math.max(bbox.maxLat - bbox.minLat, 0.01);
  const scale = Math.min(
    (width - padding * 2) / lonSpan,
    (height - padding * 2) / latSpan
  );
  const xOffset = (width - lonSpan * scale) / 2;
  const yOffset = (height - latSpan * scale) / 2;

  return rings
    .map((ring) =>
      ring
        .map((pt, idx) => {
          const x = xOffset + (pt[0] - bbox.minLon) * scale;
          const y = height - yOffset - (pt[1] - bbox.minLat) * scale;
          return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
        })
        .join(" ") + " Z"
    )
    .join(" ");
}

function radianceFillColor(
  value: number | null | undefined,
  isSelected: boolean,
  isHovered: boolean,
  matchesSearch: boolean
): string {
  if (isSelected) return "#38bdf8";
  if (isHovered) return "#0284c7";
  if (value !== null && value !== undefined && !Number.isNaN(value)) {
    if (value >= 25) return "#f59e0b";
    if (value >= 10) return "#0d9488";
    if (value >= 2) return "#1e40af";
    return "#1e293b";
  }
  if (matchesSearch) return "#1e3a5f";
  return "#0f172a";
}

export function TamilNaduMap({
  features,
  selectedCode,
  onSelectDistrict,
  viirsByGeoCode = {},
  searchFilter = "",
}: TamilNaduMapProps) {
  const [hoveredCode, setHoveredCode] = useState<string | null>(null);
  const [zoomToSelected, setZoomToSelected] = useState(false);
  const [renderMode, setRenderMode] = useState<"vector" | "maplibre">("vector");
  const [maplibreStatus, setMaplibreStatus] = useState<string>("idle");
  const mapContainerRef = useRef<HTMLDivElement | null>(null);

  const districtFeatures = useMemo(
    () =>
      features.filter(
        (f) =>
          f.properties.level === "district" &&
          (f.properties.state_code === "IND-TN" || !f.properties.state_code)
      ),
    [features]
  );

  const activeFeatures = useMemo(() => {
    if (zoomToSelected && selectedCode) {
      const selected = districtFeatures.filter(
        (f) => f.properties.code === selectedCode
      );
      if (selected.length > 0) return selected;
    }
    return districtFeatures;
  }, [districtFeatures, selectedCode, zoomToSelected]);

  const bbox = useMemo(() => computeBBox(activeFeatures), [activeFeatures]);

  const hoveredFeature = useMemo(
    () =>
      districtFeatures.find((f) => f.properties.code === hoveredCode) ?? null,
    [districtFeatures, hoveredCode]
  );

  const normalizedQuery = searchFilter.trim().toLowerCase();

  useEffect(() => {
    if (renderMode !== "maplibre" || !mapContainerRef.current) return;
    if (districtFeatures.length === 0) return;

    let cancelled = false;
    let mapInstance: { remove: () => void } | null = null;

    async function mountMapLibre() {
      try {
        const maplibregl = (await import("maplibre-gl")).default;
        if (cancelled || !mapContainerRef.current) return;
        const map = new maplibregl.Map({
          container: mapContainerRef.current,
          center: [78.6569, 11.1271],
          zoom: 6.1,
          style: {
            version: 8,
            sources: {
              tn_districts: {
                type: "geojson",
                data: {
                  type: "FeatureCollection",
                  features: districtFeatures as unknown as GeoJSON.Feature[],
                },
              },
            },
            layers: [
              {
                id: "bg",
                type: "background",
                paint: { "background-color": "#060b16" },
              },
              {
                id: "district-fill",
                type: "fill",
                source: "tn_districts",
                paint: {
                  "fill-color": "#0f2942",
                  "fill-opacity": 0.78,
                },
              },
              {
                id: "district-outline",
                type: "line",
                source: "tn_districts",
                paint: {
                  "line-color": "#38bdf8",
                  "line-width": 1.2,
                },
              },
            ],
          },
        });
        map.on("click", "district-fill", (ev) => {
          const code = ev.features?.[0]?.properties?.code;
          if (typeof code === "string") {
            onSelectDistrict(code);
          }
        });
        mapInstance = map;
        setMaplibreStatus("ready");
      } catch (err) {
        setMaplibreStatus(
          err instanceof Error ? `unavailable (${err.message})` : "unavailable"
        );
        setRenderMode("vector");
      }
    }

    void mountMapLibre();
    return () => {
      cancelled = true;
      if (mapInstance) {
        mapInstance.remove();
      }
    };
  }, [renderMode, districtFeatures, onSelectDistrict]);

  if (districtFeatures.length === 0) {
    return (
      <div className="flex h-[440px] flex-col items-center justify-center rounded-lg border border-dashed border-slate-700 bg-slate-950/60 p-6 text-center">
        <Compass className="mb-3 h-8 w-8 text-slate-500" />
        <p className="text-sm font-medium text-slate-200">
          No Tamil Nadu district boundaries loaded
        </p>
        <p className="mt-1 max-w-md text-xs text-slate-400">
          Run{" "}
          <code className="rounded bg-slate-900 px-1.5 py-0.5 text-sky-300">
            python -m data_engine geography import-boundaries
          </code>{" "}
          to import verified administrative boundaries.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge variant="info">
            {districtFeatures.length} Tamil Nadu Districts
          </Badge>
          {Object.keys(viirsByGeoCode).length === 0 ? (
            <Badge variant="warning">VIIRS Radiance Unavailable</Badge>
          ) : (
            <Badge variant="online">VIIRS Overlay Active</Badge>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setZoomToSelected((v) => !v)}
            disabled={!selectedCode}
            title="Toggle zoom to selected district"
          >
            {zoomToSelected ? (
              <>
                <ZoomOut className="mr-1.5 h-3.5 w-3.5" />
                Full State
              </>
            ) : (
              <>
                <ZoomIn className="mr-1.5 h-3.5 w-3.5" />
                Zoom District
              </>
            )}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setZoomToSelected(false);
              setRenderMode((m) => (m === "vector" ? "maplibre" : "vector"));
            }}
          >
            <Layers className="mr-1.5 h-3.5 w-3.5" />
            {renderMode === "vector" ? "MapLibre GL" : "SVG Vector"}
          </Button>
          {zoomToSelected && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setZoomToSelected(false)}
              aria-label="Reset zoom"
            >
              <Maximize2 className="h-3.5 w-3.5" />
            </Button>
          )}
        </div>
      </div>

      <div className="relative overflow-hidden rounded-lg border border-slate-800 bg-[#060b16]">
        {renderMode === "maplibre" ? (
          <div
            ref={mapContainerRef}
            className="h-[440px] w-full"
            data-testid="maplibre-container"
          />
        ) : (
          <svg
            viewBox="0 0 600 520"
            className="h-[440px] w-full select-none"
            role="img"
            aria-label="Tamil Nadu District Administrative Boundaries Map"
          >
            {districtFeatures.map((feat) => {
              const code = feat.properties.code;
              const name = feat.properties.name;
              const isSelected = code === selectedCode;
              const isHovered = code === hoveredCode;
              const matchesSearch =
                Boolean(normalizedQuery) &&
                (name.toLowerCase().includes(normalizedQuery) ||
                  code.toLowerCase().includes(normalizedQuery));
              const dimNonMatch = Boolean(normalizedQuery) && !matchesSearch;
              const viirsVal = viirsByGeoCode[code]?.value ?? null;
              const d = ringToPath(extractRings(feat.geometry), bbox, 600, 520);

              return (
                <path
                  key={code}
                  d={d}
                  fill={radianceFillColor(
                    viirsVal,
                    isSelected,
                    isHovered,
                    matchesSearch
                  )}
                  fillOpacity={dimNonMatch ? 0.35 : 0.9}
                  stroke={
                    isSelected
                      ? "#e0f2fe"
                      : matchesSearch
                        ? "#fbbf24"
                        : "#38bdf8"
                  }
                  strokeWidth={isSelected ? 2 : matchesSearch ? 1.5 : 0.75}
                  className="cursor-pointer transition-colors duration-150"
                  onMouseEnter={() => setHoveredCode(code)}
                  onMouseLeave={() => setHoveredCode(null)}
                  onClick={() => onSelectDistrict(code)}
                  data-district-code={code}
                  aria-label={name}
                >
                  <title>{`${name} (${code})`}</title>
                </path>
              );
            })}
          </svg>
        )}

        {hoveredFeature && (
          <div className="pointer-events-none absolute left-3 top-3 rounded border border-slate-700 bg-slate-950/90 px-3 py-2 text-xs shadow-lg">
            <div className="font-semibold text-slate-100">
              {hoveredFeature.properties.name}
            </div>
            <div className="font-mono text-[11px] text-sky-400">
              {hoveredFeature.properties.code}
            </div>
            {hoveredFeature.properties.area_sq_km !== undefined &&
              hoveredFeature.properties.area_sq_km !== null && (
                <div className="mt-1 text-slate-300">
                  Area: {hoveredFeature.properties.area_sq_km.toLocaleString()}{" "}
                  km²
                </div>
              )}
            <div className="text-slate-400">
              VIIRS NTL:{" "}
              {viirsByGeoCode[hoveredFeature.properties.code]?.value !==
                undefined &&
              viirsByGeoCode[hoveredFeature.properties.code]?.value !== null
                ? `${viirsByGeoCode[hoveredFeature.properties.code]?.value?.toFixed(2)} nW/cm²/sr`
                : "Unavailable (GEE auth required)"}
            </div>
          </div>
        )}

        {maplibreStatus !== "idle" &&
          maplibreStatus !== "ready" &&
          renderMode === "vector" && (
            <div className="border-t border-slate-800 bg-slate-950/90 px-3 py-1.5 text-[11px] text-amber-300">
              MapLibre WebGL {maplibreStatus}; rendering precision SVG vector
              polygons.
            </div>
          )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800/80 bg-slate-950/50 px-3 py-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-medium text-slate-300">Legend:</span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#0f172a] ring-1 ring-sky-400/50" />
            Boundary Verified (No VIIRS Raster)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#38bdf8]" />
            Selected District
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#0d9488]" />
            VIIRS Medium Radiance
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#f59e0b]" />
            VIIRS High Radiance
          </span>
        </div>
        <span className="font-mono text-[10px] text-slate-500">
          CRS: EPSG:4326 | Area: EPSG:6933 (No GDP estimates in M3)
        </span>
      </div>
    </div>
  );
}
