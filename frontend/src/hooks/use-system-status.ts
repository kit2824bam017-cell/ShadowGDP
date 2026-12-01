"use client";

import { useQuery } from "@tanstack/react-query";

import { shadowGdpApi } from "@/lib/api";

export function useHealthQuery() {
  return useQuery({
    queryKey: ["system", "health"],
    queryFn: shadowGdpApi.getHealth,
    refetchInterval: 15_000,
  });
}

export function useSystemStatusQuery() {
  return useQuery({
    queryKey: ["system", "status"],
    queryFn: shadowGdpApi.getSystemStatus,
    refetchInterval: 15_000,
  });
}

export function useSystemComponentsQuery() {
  return useQuery({
    queryKey: ["system", "components"],
    queryFn: shadowGdpApi.getSystemComponents,
  });
}

export function useRegionsQuery(geoType?: string) {
  return useQuery({
    queryKey: ["regions", geoType ?? "all"],
    queryFn: () => shadowGdpApi.getRegions(geoType),
    retry: 0,
  });
}
