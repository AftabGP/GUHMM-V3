import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchSimulationParameters,
  fetchScenarioPresets,
  fetchSavedScenarios,
  postCounterfactual,
  postSaveScenario,
} from "@/lib/api";

export function useSimulationParameters() {
  return useQuery({
    queryKey: ["simulation", "parameters"],
    queryFn: fetchSimulationParameters,
    staleTime: 60_000,
  });
}

export function useScenarioPresets() {
  return useQuery({
    queryKey: ["simulation", "presets"],
    queryFn: fetchScenarioPresets,
    staleTime: 60_000,
  });
}

export function useCounterfactual() {
  return useMutation({
    mutationFn: postCounterfactual,
  });
}

export function useSavedScenarios() {
  return useQuery({
    queryKey: ["simulation", "saved-scenarios"],
    queryFn: fetchSavedScenarios,
    staleTime: 30_000,
  });
}

export function useSaveScenario() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: postSaveScenario,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["simulation", "saved-scenarios"] });
    },
  });
}
