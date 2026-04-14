import { useQuery } from "@tanstack/react-query";
import {
  fetchRuns,
  fetchRunDetail,
  fetchAnalysis,
  fetchBenchmarks,
  fetchDistributions,
  fetchEvents,
} from "@/lib/api";

export function useRuns(offset = 0, limit = 50, runType?: string) {
  return useQuery({
    queryKey: ["runs", offset, limit, runType],
    queryFn: () => fetchRuns(offset, limit, runType),
  });
}

export function useRunDetail(runId: string) {
  return useQuery({
    queryKey: ["runs", runId],
    queryFn: () => fetchRunDetail(runId),
    enabled: !!runId,
  });
}

export function useAnalysis(runId: string) {
  return useQuery({
    queryKey: ["analysis", runId],
    queryFn: () => fetchAnalysis(runId),
    enabled: !!runId,
  });
}

export function useBenchmarks(runId: string) {
  return useQuery({
    queryKey: ["benchmarks", runId],
    queryFn: () => fetchBenchmarks(runId),
    enabled: !!runId,
  });
}

export function useDistributions(runId: string) {
  return useQuery({
    queryKey: ["distributions", runId],
    queryFn: () => fetchDistributions(runId),
    enabled: !!runId,
  });
}

export function useEvents(runId: string) {
  return useQuery({
    queryKey: ["events", runId],
    queryFn: () => fetchEvents(runId),
    enabled: !!runId,
  });
}
