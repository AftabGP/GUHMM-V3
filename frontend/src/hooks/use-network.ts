/**
 * TanStack Query hooks for the Network Visualizer API (Sprint 33).
 */

import { useQuery } from "@tanstack/react-query";
import {
  fetchNetworkGraph,
  fetchCentrality,
  fetchCommunities,
  fetchContagionPath,
  fetchNeighborhood,
} from "@/lib/api";

export function useNetworkGraph(
  params: {
    tier?: number;
    min_tier?: number;
    max_tier?: number;
    jurisdiction?: string;
    institution_type?: string;
    relationship_type?: string;
    include_centrality?: boolean;
  } = {},
) {
  return useQuery({
    queryKey: ["network", "graph", params],
    queryFn: () => fetchNetworkGraph(params),
    staleTime: 60_000,
  });
}

export function useCentrality(algorithm: string = "all") {
  return useQuery({
    queryKey: ["network", "centrality", algorithm],
    queryFn: () => fetchCentrality(algorithm),
    staleTime: 60_000,
  });
}

export function useCommunities() {
  return useQuery({
    queryKey: ["network", "communities"],
    queryFn: fetchCommunities,
    staleTime: 60_000,
  });
}

export function useContagionPath(
  source: string | null,
  target: string | null,
  k: number = 3,
) {
  return useQuery({
    queryKey: ["network", "contagion-path", source, target, k],
    queryFn: () => fetchContagionPath(source!, target!, k),
    enabled: !!source && !!target && source !== target,
    staleTime: 30_000,
  });
}

export function useNeighborhood(nodeId: string | null, hops: number = 1) {
  return useQuery({
    queryKey: ["network", "neighborhood", nodeId, hops],
    queryFn: () => fetchNeighborhood(nodeId!, hops),
    enabled: !!nodeId,
    staleTime: 30_000,
  });
}
