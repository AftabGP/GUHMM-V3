import { useQuery } from "@tanstack/react-query";
import { fetchSystemicRisk } from "@/lib/api";

export function useSystemicRisk() {
  return useQuery({
    queryKey: ["risk", "systemic"],
    queryFn: fetchSystemicRisk,
    staleTime: 60_000,
  });
}
