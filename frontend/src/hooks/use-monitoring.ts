import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, useCallback } from "react";
import {
  fetchMonitoringState,
  fetchCountryState,
  fetchTrafficLightGrid,
  fetchAlerts,
  fetchForwardProjection,
  fetchPatternMatch,
  fetchIngestionStatus,
  postIngestionTrigger,
  type MonitoringOverviewResponse,
  type CountryMonitoringResponse,
  type TrafficLightGridResponse,
  type AlertListResponse,
  type ForwardProjectionResponse,
  type PatternMatchResponse,
  type IngestionStatusResponse,
} from "@/lib/api";

export function useMonitoringState() {
  return useQuery<MonitoringOverviewResponse>({
    queryKey: ["monitoring", "state"],
    queryFn: fetchMonitoringState,
    staleTime: 60_000,
  });
}

export function useCountryState(countryCode: string | undefined) {
  return useQuery<CountryMonitoringResponse>({
    queryKey: ["monitoring", "state", countryCode],
    queryFn: () => fetchCountryState(countryCode!),
    enabled: !!countryCode,
    staleTime: 60_000,
  });
}

export function useTrafficLightGrid() {
  return useQuery<TrafficLightGridResponse>({
    queryKey: ["monitoring", "traffic-lights"],
    queryFn: fetchTrafficLightGrid,
    staleTime: 60_000,
  });
}

export function useAlerts(opts?: {
  country_code?: string;
  level?: string;
  limit?: number;
}) {
  return useQuery<AlertListResponse>({
    queryKey: ["monitoring", "alerts", opts],
    queryFn: () => fetchAlerts(opts),
    staleTime: 15_000,
  });
}

export function useForwardProjection(
  countryCode: string | undefined,
  horizon?: number,
) {
  return useQuery<ForwardProjectionResponse>({
    queryKey: ["monitoring", "forward", countryCode, horizon],
    queryFn: () => fetchForwardProjection(countryCode!, horizon),
    enabled: !!countryCode,
    staleTime: 60_000,
  });
}

export function usePatternMatch(countryCode: string | undefined) {
  return useQuery<{ country_code: string; matches: PatternMatchResponse[] }>({
    queryKey: ["monitoring", "pattern-match", countryCode],
    queryFn: () => fetchPatternMatch(countryCode!),
    enabled: !!countryCode,
    staleTime: 60_000,
  });
}

export function useIngestionStatus() {
  return useQuery<IngestionStatusResponse>({
    queryKey: ["monitoring", "ingestion", "status"],
    queryFn: fetchIngestionStatus,
    staleTime: 30_000,
  });
}

export function useTriggerIngestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (source?: string) => postIngestionTrigger(source),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["monitoring"] });
    },
  });
}

/** SSE hook for real-time monitoring stream. */
export function useMonitoringStream(opts?: {
  interval?: number;
  country_code?: string;
  enabled?: boolean;
}) {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  const close = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
      setConnected(false);
    }
  }, []);

  useEffect(() => {
    if (opts?.enabled === false) {
      close();
      return;
    }

    const params = new URLSearchParams();
    if (opts?.interval) params.set("interval", String(opts.interval));
    if (opts?.country_code) params.set("country_code", opts.country_code);
    const qs = params.toString();

    const es = new EventSource(`/api/v1/monitoring/stream${qs ? `?${qs}` : ""}`);
    esRef.current = es;

    es.onopen = () => {
      setConnected(true);
      setError(null);
    };

    es.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        setData(payload);
      } catch {
        setError("Failed to parse SSE data");
      }
    };

    es.onerror = () => {
      setError("SSE connection error");
      setConnected(false);
    };

    return () => {
      es.close();
      esRef.current = null;
    };
  }, [opts?.interval, opts?.country_code, opts?.enabled, close]);

  return { data, error, connected, close };
}
