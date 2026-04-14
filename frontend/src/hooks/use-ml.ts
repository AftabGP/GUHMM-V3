import { useQuery } from "@tanstack/react-query";
import {
  fetchSurrogateStatus,
  fetchEarlyWarningOverview,
  fetchEarlyWarningCountry,
  fetchRegimeTransitions,
  fetchOpportunities,
  fetchTradeSignals,
  fetchBacktestResults,
  type SurrogateStatusResponse,
  type CrisisProbabilityOverviewResponse,
  type CrisisProbabilityResponse,
  type RegimeTransitionResponse,
  type OpportunityResponse,
  type TradeSignalResponse,
  type BacktestResultsResponse,
} from "@/lib/api";

export function useSurrogateStatus() {
  return useQuery<SurrogateStatusResponse>({
    queryKey: ["ml", "surrogate", "status"],
    queryFn: fetchSurrogateStatus,
    staleTime: 60_000,
  });
}

export function useEarlyWarningOverview() {
  return useQuery<CrisisProbabilityOverviewResponse>({
    queryKey: ["ml", "early-warning", "overview"],
    queryFn: fetchEarlyWarningOverview,
    staleTime: 60_000,
  });
}

export function useEarlyWarningCountry(countryCode: string | undefined) {
  return useQuery<CrisisProbabilityResponse>({
    queryKey: ["ml", "early-warning", countryCode],
    queryFn: () => fetchEarlyWarningCountry(countryCode!),
    enabled: !!countryCode,
    staleTime: 60_000,
  });
}

export function useRegimeTransitions(opts?: {
  current_regime?: string;
  horizon?: number;
}) {
  return useQuery<RegimeTransitionResponse>({
    queryKey: ["ml", "regime", "transitions", opts],
    queryFn: () => fetchRegimeTransitions(opts),
    staleTime: 60_000,
  });
}

export function useOpportunities(minConviction?: number) {
  return useQuery<OpportunityResponse>({
    queryKey: ["ml", "opportunities", minConviction],
    queryFn: () => fetchOpportunities(minConviction),
    staleTime: 30_000,
  });
}

export function useTradeSignals(opts?: {
  kelly_fraction?: number;
  max_position?: number;
}) {
  return useQuery<TradeSignalResponse>({
    queryKey: ["ml", "signals", opts],
    queryFn: () => fetchTradeSignals(opts),
    staleTime: 30_000,
  });
}

export function useBacktestResults() {
  return useQuery<BacktestResultsResponse>({
    queryKey: ["ml", "backtest"],
    queryFn: fetchBacktestResults,
    staleTime: 60_000,
  });
}
