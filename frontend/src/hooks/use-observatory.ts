"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { shadowGdpApi } from "@/lib/api";

export function useDataSourcesQuery() {
  return useQuery({
    queryKey: ["observatory", "data-sources"],
    queryFn: shadowGdpApi.getDataSources,
    refetchInterval: 15_000,
  });
}

export function useIngestionRunsQuery(limit = 25) {
  return useQuery({
    queryKey: ["observatory", "ingestion-runs", limit],
    queryFn: () => shadowGdpApi.getIngestionRuns(limit),
    refetchInterval: 10_000,
  });
}

export function useDataQualitySummaryQuery() {
  return useQuery({
    queryKey: ["observatory", "data-quality"],
    queryFn: shadowGdpApi.getDataQualitySummary,
    refetchInterval: 15_000,
  });
}

export function useDataCoverageQuery() {
  return useQuery({
    queryKey: ["observatory", "data-coverage"],
    queryFn: shadowGdpApi.getDataCoverage,
    refetchInterval: 20_000,
  });
}

export function useObservationsQuery(source?: string, limit = 15) {
  return useQuery({
    queryKey: ["observatory", "observations", source ?? "all", limit],
    queryFn: () => shadowGdpApi.getObservations({ source, limit }),
    refetchInterval: 20_000,
  });
}

export function useTriggerIngestionMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sourceCode,
      datasetCode,
    }: {
      sourceCode: string;
      datasetCode?: string;
    }) =>
      shadowGdpApi.triggerIngestionRun(sourceCode, {
        dataset_code: datasetCode,
        limit: 1,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["observatory"] });
    },
  });
}

export function useTriggerBackfillMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      sourceCode: string;
      start_date: string;
      end_date: string;
    }) =>
      shadowGdpApi.triggerBackfill(payload.sourceCode, {
        start_date: payload.start_date,
        end_date: payload.end_date,
        confirm_backfill: true,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["observatory"] });
    },
  });
}

export function useRetryRunMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (runId: string) => shadowGdpApi.retryIngestionRun(runId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["observatory"] });
    },
  });
}
