"use client";

import { useQuery } from "@tanstack/react-query";

import { shadowGdpApi } from "@/lib/api";

export function useGeographyDistricts(stateCode?: string, search?: string) {
  return useQuery({
    queryKey: ["geography-districts", stateCode ?? "", search ?? ""],
    queryFn: () =>
      shadowGdpApi.getGeographyDistricts({ state_code: stateCode, search }),
  });
}

export function useGeographyBoundaries(level?: string, stateCode?: string) {
  return useQuery({
    queryKey: ["geography-boundaries", level ?? "", stateCode ?? ""],
    queryFn: () =>
      shadowGdpApi.getGeographyBoundaries({ level, state_code: stateCode }),
  });
}

export function useGeographyCoverage() {
  return useQuery({
    queryKey: ["geography-coverage"],
    queryFn: shadowGdpApi.getGeographyCoverage,
  });
}

export function useGeospatialRuns() {
  return useQuery({
    queryKey: ["geospatial-runs"],
    queryFn: () => shadowGdpApi.getGeospatialRuns(30),
  });
}

export function useViirsDistrictAggregates() {
  return useQuery({
    queryKey: ["viirs-district-aggregates"],
    queryFn: () => shadowGdpApi.getViirsDistrictAggregates(100),
  });
}

export function useFeatureDefinitions() {
  return useQuery({
    queryKey: ["feature-definitions"],
    queryFn: shadowGdpApi.getFeatureDefinitions,
  });
}

export function useFeatureObservations(filters: {
  feature_code?: string;
  geo_code?: string;
  geo_type?: string;
  frequency?: string;
  quality_status?: string;
  limit?: number;
}) {
  return useQuery({
    queryKey: ["feature-observations", filters],
    queryFn: () => shadowGdpApi.getFeatureObservations(filters),
  });
}

export function useFeatureQualitySummary() {
  return useQuery({
    queryKey: ["feature-quality-summary"],
    queryFn: shadowGdpApi.getFeatureQualitySummary,
  });
}

export function useFeatureLineage(observationId: string | null) {
  return useQuery({
    queryKey: ["feature-lineage", observationId ?? ""],
    queryFn: () => shadowGdpApi.getFeatureLineage(observationId as string),
    enabled: Boolean(observationId),
  });
}
