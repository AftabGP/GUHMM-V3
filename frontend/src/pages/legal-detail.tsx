import { useParams, Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table, TableHeader, TableBody, TableRow, TableHead, TableCell,
} from "@/components/ui/table";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { PublicationGate } from "@/components/education/publication-gate";
import { useLegalBasisDetail } from "@/hooks/use-ontology";
import { ArrowLeft } from "lucide-react";

const DOC_TYPE_CONTEXT: Record<string, string> = {
  regulation:
    "A binding legal rule that directly constrains agent behaviour. Changes to regulations are simulated as parameter shocks in counterfactual analysis.",
  legislation:
    "Primary law enacted by a legislature. Provides the legal authority for regulatory parameters.",
  directive:
    "An EU directive requiring national transposition. Creates jurisdiction-specific parameter variations.",
  standard:
    "A technical standard issued by an international body (Basel Committee, IOSCO). Sets the floor for national regulations.",
  guidance:
    "Non-binding supervisory guidance that may influence agent behaviour through 'soft law' channels.",
};

export function LegalDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, isError } = useLegalBasisDetail(id ?? "");

  if (!id) return null;

  return (
    <ChapterWrapper
      chapterPath="/legal"
      parentPath="/legal"
      fallbackTitle="Legal Basis Detail"
      whatThisShows="A specific regulatory or legislative document and all the model parameters it governs. This is the provenance chain from law to simulation."
      whyItMatters="Every parameter in GUHMM traces back to a legal source. This page shows exactly which parameters are affected when a specific regulation changes -- the foundation for policy counterfactual analysis."
    >
      <Link
        to="/legal"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> Back to legal bases
      </Link>

      {isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : isError || !data ? (
        <p className="text-destructive">Legal basis not found.</p>
      ) : (
        <>
          <h3 className="text-lg font-semibold">{data.name}</h3>

          {/* Document type context */}
          {DOC_TYPE_CONTEXT[data.document_type] && (
            <div className="rounded-lg border border-border/50 bg-muted/20 px-4 py-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1">
                What this type of document means
              </p>
              <p className="text-sm text-muted-foreground">
                {DOC_TYPE_CONTEXT[data.document_type]}
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Details</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {data.citation && (
                  <p>
                    <span className="text-muted-foreground">Citation:</span>{" "}
                    {data.citation}
                  </p>
                )}
                <p>
                  <span className="text-muted-foreground">Type:</span>{" "}
                  <Badge variant="secondary">{data.document_type}</Badge>
                </p>
                <p>
                  <span className="text-muted-foreground">Jurisdiction:</span>{" "}
                  {data.jurisdiction}
                </p>
                {data.effective_date && (
                  <p>
                    <span className="text-muted-foreground">Effective date:</span>{" "}
                    {data.effective_date}
                  </p>
                )}
                {data.url && (
                  <a
                    href={data.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-block text-primary hover:underline"
                  >
                    Source document
                  </a>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Linked parameters */}
          {data.parameters.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">
                  Linked Parameters ({data.parameters.length})
                  <span className="ml-2 text-xs font-normal text-muted-foreground">
                    Parameters governed by this legal basis
                  </span>
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Name</TableHead>
                      <TableHead>Value</TableHead>
                      <TableHead>Unit</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Jurisdiction</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.parameters.map((p) => (
                      <TableRow key={p.id}>
                        <TableCell>
                          <Link
                            to={`/ontology/parameters/${p.id}`}
                            className="text-primary hover:underline"
                          >
                            {p.name}
                          </Link>
                        </TableCell>
                        <TableCell className="font-mono">
                          <PublicationGate explanation={`Calibrated (${p.parameter_type})`}>
                            {String(p.value)}
                          </PublicationGate>
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {p.unit ?? "---"}
                        </TableCell>
                        <TableCell>
                          <Badge variant="secondary">{p.parameter_type}</Badge>
                        </TableCell>
                        <TableCell>{p.jurisdiction}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </ChapterWrapper>
  );
}
