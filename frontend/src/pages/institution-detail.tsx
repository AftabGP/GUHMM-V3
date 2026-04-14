import { useParams, Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { PublicationGate } from "@/components/education/publication-gate";
import { useInstitutionDetail } from "@/hooks/use-ontology";
import { ArrowLeft } from "lucide-react";

const GSIB_BUCKET_EXPLAINERS: Record<number, string> = {
  1: "1.0% additional CET1 surcharge",
  2: "1.5% additional CET1 surcharge",
  3: "2.0% additional CET1 surcharge",
  4: "2.5% additional CET1 surcharge",
  5: "3.5% additional CET1 surcharge (empty bucket -- deterrent)",
};

const TIER_SIGNIFICANCE: Record<number, string> = {
  1: "Monetary authorities that set interest rates and manage foreign exchange reserves. The apex of the financial hierarchy.",
  2: "Banking supervisors that set and enforce prudential regulations. They determine the rules under which all banks operate.",
  3: "Securities regulators overseeing capital markets, exchanges, and investment firms.",
  4: "Insurance supervisors enforcing solvency requirements. Solvency II's 0% spread charge on sovereigns is set here.",
  5: "International bodies (IMF, BIS, FSB) that coordinate global financial standards.",
  6: "Government debt management offices that issue sovereign bonds -- the privileged asset class.",
  7: "Global Systemically Important Banks. Each is individually modelled with jurisdiction-specific regulatory parameters.",
  8: "Central counterparties that clear derivatives, reducing bilateral counterparty risk but concentrating it.",
  9: "Swap execution facilities and exchanges where standardised derivatives are traded.",
  10: "Insurance companies subject to Solvency II. Their 0% sovereign spread charge creates structural bond demand.",
  11: "Pension funds with liability-driven investment mandates that create structural demand for long-dated sovereign bonds.",
  12: "Money market funds subject to SEC 2a-7 rules. Their NAV stability requirement makes them vulnerable to runs.",
  13: "Asset managers and sovereign wealth funds managing large institutional portfolios.",
  14: "Real estate entities -- REITs, mortgage insurers, servicers -- connected to the credit-property feedback loop.",
  15: "FX desks and cross-currency products that transmit monetary hierarchy across borders.",
  16: "Production network sectors (20 ISIC industries) linked through Leontief input-output relationships.",
  17: "Climate standards, carbon markets, OFC authorities, and sanctions programmes.",
};

export function InstitutionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, isError } = useInstitutionDetail(id ?? "");

  if (!id) return null;

  return (
    <ChapterWrapper
      chapterPath="/ontology"
      parentPath="/ontology"
      fallbackTitle="Institution Detail"
      whatThisShows="Detailed information about a specific institution in the GUHMM ontology, including its regulatory classification, jurisdiction, and systemic significance."
      whyItMatters="Each institution's tier and type determine its balance sheet constraints and behavioural rules in the simulation. A Tier 7 G-SIB operates under fundamentally different constraints than a Tier 12 money market fund."
    >
      <Link
        to="/ontology"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> Back to institutions
      </Link>

      {isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : isError || !data ? (
        <p className="text-destructive">Institution not found.</p>
      ) : (
        <>
          <h3 className="text-lg font-semibold">
            {data.acronym} -- {data.name}
          </h3>
          <p className="text-sm text-muted-foreground">
            Tier {data.tier} / {data.jurisdiction} / {data.institution_type}
          </p>

          {/* Tier significance */}
          {TIER_SIGNIFICANCE[data.tier] && (
            <div className="rounded-lg border border-border/50 bg-muted/20 px-4 py-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1">
                Tier {data.tier} significance
              </p>
              <p className="text-sm text-muted-foreground">
                {TIER_SIGNIFICANCE[data.tier]}
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Classification</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p>
                  <span className="text-muted-foreground">Type:</span>{" "}
                  {data.institution_type}
                </p>
                <p>
                  <span className="text-muted-foreground">Tier:</span>{" "}
                  {data.tier}
                </p>
                <p>
                  <span className="text-muted-foreground">Jurisdiction:</span>{" "}
                  {data.jurisdiction}
                </p>
                <p>
                  <span className="text-muted-foreground">G-SIB:</span>{" "}
                  {data.is_gsib ? (
                    <>
                      <Badge className="ml-1">Bucket {data.gsib_bucket}</Badge>
                      {data.gsib_bucket && GSIB_BUCKET_EXPLAINERS[data.gsib_bucket] && (
                        <span className="ml-2 text-xs text-muted-foreground">
                          ({GSIB_BUCKET_EXPLAINERS[data.gsib_bucket]})
                        </span>
                      )}
                    </>
                  ) : (
                    "No"
                  )}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Identifiers</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p>
                  <span className="text-muted-foreground">LEI:</span>{" "}
                  <PublicationGate explanation="Legal Entity Identifier (20-character ISO 17442)">
                    {data.lei ?? "---"}
                  </PublicationGate>
                </p>
                <p>
                  <span className="text-muted-foreground">BIC:</span>{" "}
                  <PublicationGate explanation="Business Identifier Code (ISO 9362)">
                    {data.bic ?? "---"}
                  </PublicationGate>
                </p>
                {data.notes && (
                  <p>
                    <span className="text-muted-foreground">Notes:</span>{" "}
                    {data.notes}
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </ChapterWrapper>
  );
}
