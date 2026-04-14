/**
 * TanStack Query hooks for the scenario pipeline — Sprint 36.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchScenarioLibrary,
  fetchScenarioDetail,
  postRunScenario,
  fetchJobResults,
  fetchJobTrajectories,
  fetchPipelineJobs,
  type ScenarioLibraryEntry,
  type PipelineJobSummary,
  type PipelineResultResponse,
  type TrajectoryResponse,
} from "@/lib/api";

export function useScenarioLibrary(params?: {
  severity?: string;
  region?: string;
}) {
  return useQuery<ScenarioLibraryEntry[]>({
    queryKey: ["scenarios", "library", params?.severity, params?.region],
    queryFn: () => fetchScenarioLibrary(params),
    staleTime: 60_000,
  });
}

export function useScenarioDetail(scenarioId: string | undefined) {
  return useQuery<Record<string, unknown>>({
    queryKey: ["scenarios", "detail", scenarioId],
    queryFn: () => fetchScenarioDetail(scenarioId!),
    enabled: !!scenarioId,
    staleTime: 60_000,
  });
}

export function useRunScenario() {
  const qc = useQueryClient();
  return useMutation<
    PipelineJobSummary,
    Error,
    { scenario_id: string; replications?: number; quarters?: number }
  >({
    mutationFn: postRunScenario,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["scenarios", "jobs"] });
    },
  });
}

export function usePipelineJobs() {
  return useQuery<PipelineJobSummary[]>({
    queryKey: ["scenarios", "jobs"],
    queryFn: fetchPipelineJobs,
    staleTime: 10_000,
  });
}

export function useJobResults(jobId: string | undefined) {
  return useQuery<PipelineResultResponse>({
    queryKey: ["scenarios", "results", jobId],
    queryFn: () => fetchJobResults(jobId!),
    enabled: !!jobId,
    staleTime: 30_000,
  });
}

export function useJobTrajectories(jobId: string | undefined) {
  return useQuery<TrajectoryResponse>({
    queryKey: ["scenarios", "trajectories", jobId],
    queryFn: () => fetchJobTrajectories(jobId!),
    enabled: !!jobId,
    staleTime: 30_000,
  });
}
