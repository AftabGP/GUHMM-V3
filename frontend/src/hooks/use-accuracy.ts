/**
 * TanStack Query hooks for Sprint 40 accuracy evaluation API.
 */
import { useQuery } from "@tanstack/react-query";
import {
  fetchAccuracyReport,
  fetchAccuracyPerCrisis,
  fetchAccuracyAUROCComparison,
  fetchAccuracyChannelDecomposition,
  fetchAccuracyModelEvolution,
  fetchAccuracyContagionDiagnostics,
} from "@/lib/api";

export function useAccuracyReport() {
  return useQuery({
    queryKey: ["accuracy", "report"],
    queryFn: fetchAccuracyReport,
    staleTime: 60_000,
  });
}

export function useAccuracyPerCrisis() {
  return useQuery({
    queryKey: ["accuracy", "per-crisis"],
    queryFn: fetchAccuracyPerCrisis,
    staleTime: 60_000,
  });
}

export function useAccuracyAUROCComparison() {
  return useQuery({
    queryKey: ["accuracy", "auroc-comparison"],
    queryFn: fetchAccuracyAUROCComparison,
    staleTime: 60_000,
  });
}

export function useAccuracyChannelDecomposition() {
  return useQuery({
    queryKey: ["accuracy", "channel-decomposition"],
    queryFn: fetchAccuracyChannelDecomposition,
    staleTime: 60_000,
  });
}

export function useAccuracyModelEvolution() {
  return useQuery({
    queryKey: ["accuracy", "model-evolution"],
    queryFn: fetchAccuracyModelEvolution,
    staleTime: 60_000,
  });
}

export function useAccuracyContagionDiagnostics() {
  return useQuery({
    queryKey: ["accuracy", "contagion-diagnostics"],
    queryFn: fetchAccuracyContagionDiagnostics,
    staleTime: 60_000,
  });
}
