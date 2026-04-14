/**
 * TanStack Query hooks for validation campaign endpoints — Sprint 37.
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchCampaignStatus,
  fetchBattingAverage,
  fetchBenchmarkComparison,
  fetchCrossValidationMatrix,
  fetchComputeStatus,
  postStartCampaign,
} from "@/lib/api";

export function useCampaignStatus(campaignId?: string) {
  return useQuery({
    queryKey: ["validation", "campaign", campaignId],
    queryFn: () => fetchCampaignStatus(campaignId),
    staleTime: 10_000,
    retry: false,
  });
}

export function useBattingAverage() {
  return useQuery({
    queryKey: ["validation", "batting-average"],
    queryFn: fetchBattingAverage,
    staleTime: 30_000,
    retry: false,
  });
}

export function useBenchmarkComparison() {
  return useQuery({
    queryKey: ["validation", "benchmark-comparison"],
    queryFn: fetchBenchmarkComparison,
    staleTime: 30_000,
    retry: false,
  });
}

export function useCrossValidationMatrix() {
  return useQuery({
    queryKey: ["validation", "matrix"],
    queryFn: fetchCrossValidationMatrix,
    staleTime: 30_000,
    retry: false,
  });
}

export function useComputeStatus() {
  return useQuery({
    queryKey: ["compute", "status"],
    queryFn: fetchComputeStatus,
    staleTime: 60_000,
    retry: false,
  });
}

export function useStartCampaign() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: postStartCampaign,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["validation"] });
    },
  });
}
