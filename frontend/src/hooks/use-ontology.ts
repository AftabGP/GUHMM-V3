import { useQuery } from "@tanstack/react-query";
import {
  fetchOntologySummary,
  fetchInstitutions,
  fetchInstitutionDetail,
  fetchParameters,
  fetchParameterDetail,
  fetchRelationships,
  fetchLegalBases,
  fetchLegalBasisDetail,
} from "@/lib/api";

export function useOntologySummary() {
  return useQuery({
    queryKey: ["ontology", "summary"],
    queryFn: fetchOntologySummary,
    staleTime: 60_000,
  });
}

export function useInstitutions(params: {
  tier?: number;
  jurisdiction?: string;
  institution_type?: string;
  is_gsib?: boolean;
  search?: string;
  offset?: number;
  limit?: number;
}) {
  return useQuery({
    queryKey: ["ontology", "institutions", params],
    queryFn: () => fetchInstitutions(params),
  });
}

export function useInstitutionDetail(id: string) {
  return useQuery({
    queryKey: ["ontology", "institutions", id],
    queryFn: () => fetchInstitutionDetail(id),
    enabled: !!id,
  });
}

export function useParameters(params: {
  parameter_type?: string;
  jurisdiction?: string;
  offset?: number;
  limit?: number;
}) {
  return useQuery({
    queryKey: ["ontology", "parameters", params],
    queryFn: () => fetchParameters(params),
  });
}

export function useParameterDetail(id: string) {
  return useQuery({
    queryKey: ["ontology", "parameters", id],
    queryFn: () => fetchParameterDetail(id),
    enabled: !!id,
  });
}

export function useRelationships(params: {
  relationship_type?: string;
  offset?: number;
  limit?: number;
}) {
  return useQuery({
    queryKey: ["ontology", "relationships", params],
    queryFn: () => fetchRelationships(params),
  });
}

export function useLegalBases(params: {
  jurisdiction?: string;
  document_type?: string;
  offset?: number;
  limit?: number;
}) {
  return useQuery({
    queryKey: ["ontology", "legal-bases", params],
    queryFn: () => fetchLegalBases(params),
  });
}

export function useLegalBasisDetail(id: string) {
  return useQuery({
    queryKey: ["ontology", "legal-bases", id],
    queryFn: () => fetchLegalBasisDetail(id),
    enabled: !!id,
  });
}
