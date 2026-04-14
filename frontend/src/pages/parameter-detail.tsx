import { useParams, Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { PublicationGate } from "@/components/education/publication-gate";
import { useParameterDetail } from "@/hooks/use-ontology";
import { ArrowLeft } from "lucide-react";

const PARAM_TYPE_IMPACT: Record<string, string> = {
  regulatory:
    "This parameter is set by regulation and directly constrains agent behaviour. Changing it simulates a regulatory reform.",
  policy:
    "This parameter is a policy choice. Counterfactual analysis can test what happens under alternative policy settings.",
  structural:
    "This parameter reflects economic structure. It is calibrated from national accounts data and varies by jurisdiction.",
  behavioral:
    "This parameter governs agent decision-making. It is estimated using Black-it Bayesian calibration against observed data.",
  market:
    "This parameter is determined endogenously by market interactions or observed from market data.",
  environmental:
    "This parameter captures external conditions. It is exogenous to the financial system model.",
};

export function ParameterDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, isError } = useParameterDetail(id ?? "");

  if (!id) return null;

  return (
    <ChapterWrapper
      chapterPath="/ontology/parameters"
      parentPath="/ontology/parameters"
      fallbackTitle="Parameter Detail"
      whatThisShows="Detailed view of a single model parameter: its current value, type, jurisdiction, and the legal basis that governs it."
      whyItMatters="Every parameter in GUHMM is traceable to a source -- either a legal text, empirical estimate, or calibration exercise. This transparency is what distinguishes the model from black-box approaches."
    >
      <Link
        to="/ontology/parameters"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> Back to parameters
      </Link>

      {isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : isError || !data ? (
        <p className="text-destructive">Parameter not found.</p>
      ) : (
        <>
          <h3 className="text-lg font-semibold">{data.name}</h3>

          {/* What happens if this changes */}
          {PARAM_TYPE_IMPACT[data.parameter_type] && (
            <div className="rounded-lg border border-border/50 bg-muted/20 px-4 py-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1">
                What happens if this changes?
              </p>
              <p className="text-sm text-muted-foreground">
                {PARAM_TYPE_IMPACT[data.parameter_type]}
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Value</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <div className="text-2xl font-bold">
                  <PublicationGate
                    explanation={`Calibrated ${data.parameter_type} parameter (${data.jurisdiction})`}
                  >
                    {String(data.value)}
                    {data.unit && (
                      <span className="ml-2 text-base text-muted-foreground">
                        {data.unit}
                      </span>
                    )}
                  </PublicationGate>
                </div>
                <p>
                  <span className="text-muted-foreground">Type:</span>{" "}
                  <Badge variant="secondary">{data.parameter_type}</Badge>
                </p>
                <p>
                  <span className="text-muted-foreground">Jurisdiction:</span>{" "}
                  {data.jurisdiction}
                </p>
                {data.notes && (
                  <p>
                    <span className="text-muted-foreground">Notes:</span>{" "}
                    {data.notes}
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Legal Basis</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {data.legal_basis_name ? (
                  <>
                    <p className="font-medium">{data.legal_basis_name}</p>
                    {data.legal_basis_citation && (
                      <p className="text-muted-foreground">
                        {data.legal_basis_citation}
                      </p>
                    )}
                    {data.legal_basis_url && (
                      <a
                        href={data.legal_basis_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-primary hover:underline"
                      >
                        Source document
                      </a>
                    )}
                    <p className="text-xs text-muted-foreground">
                      This parameter's value is derived from the legal source above,
                      ensuring full provenance from regulation to simulation.
                    </p>
                  </>
                ) : (
                  <div>
                    <p className="text-muted-foreground">No legal basis linked</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      This parameter may be calibrated from empirical data or
                      derived from published academic literature.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </ChapterWrapper>
  );
}
