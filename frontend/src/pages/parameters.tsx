import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table, TableHeader, TableBody, TableRow, TableHead, TableCell,
} from "@/components/ui/table";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { HowToRead } from "@/components/education/how-to-read";
import { Tip } from "@/components/education/tip";
import { PublicationGate } from "@/components/education/publication-gate";
import { useParameters } from "@/hooks/use-ontology";

const PARAM_TYPE_EXPLAINERS: Record<string, string> = {
  regulatory:
    "Set by regulators (Basel III, Solvency II, SEC). These are not estimated -- they come directly from legal texts.",
  policy:
    "Controlled by policymakers (interest rates, fiscal rules). Changed through deliberate policy decisions.",
  structural:
    "Determined by the economic structure (capital-output ratio, depreciation). Estimated from national accounts data.",
  behavioral:
    "How agents make decisions (consumption propensity, investment sensitivity). Calibrated from empirical studies.",
  market:
    "Market prices and spreads (swap rates, CDS spreads). Endogenously determined or observed.",
  environmental:
    "External conditions (climate, commodity prices). Exogenous to the financial system.",
};

const PAGE_SIZE = 50;

export function ParametersPage() {
  const [offset, setOffset] = useState(0);
  const [paramType, setParamType] = useState<string | undefined>();
  const [jurisdiction, setJurisdiction] = useState<string | undefined>();

  const { data, isLoading } = useParameters({
    parameter_type: paramType,
    jurisdiction,
    offset,
    limit: PAGE_SIZE,
  });

  return (
    <ChapterWrapper chapterPath="/ontology/parameters">
      {/* Parameter type guide */}
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
        {Object.entries(PARAM_TYPE_EXPLAINERS).map(([type, desc]) => (
          <div
            key={type}
            className="rounded-lg border border-border/50 bg-muted/20 px-3 py-2"
          >
            <Badge variant="secondary" className="mb-1">{type}</Badge>
            <p className="text-xs text-muted-foreground">{desc}</p>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div className="flex items-center gap-3">
        <Select
          value={paramType ?? ""}
          onChange={(e) => { setParamType(e.target.value || undefined); setOffset(0); }}
          className="w-44"
        >
          <option value="">All types</option>
          <option value="regulatory">regulatory</option>
          <option value="policy">policy</option>
          <option value="structural">structural</option>
          <option value="behavioral">behavioral</option>
          <option value="market">market</option>
          <option value="environmental">environmental</option>
        </Select>
        <Select
          value={jurisdiction ?? ""}
          onChange={(e) => { setJurisdiction(e.target.value || undefined); setOffset(0); }}
          className="w-32"
        >
          <option value="">All jur.</option>
          <option value="US">US</option>
          <option value="EU">EU</option>
          <option value="GB">GB</option>
          <option value="JP">JP</option>
          <option value="CH">CH</option>
          <option value="CA">CA</option>
          <option value="INTL">INTL</option>
        </Select>
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <Skeleton className="m-4 h-48" />
          ) : !data || data.parameters.length === 0 ? (
            <p className="p-4 text-sm text-muted-foreground">No parameters found.</p>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>
                      Value
                      <Tip text="In publication mode, exact calibrated values are hidden to protect intellectual property. Parameter types, names, and legal sources are shown." />
                    </TableHead>
                    <TableHead>Unit</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Jurisdiction</TableHead>
                    <TableHead>Legal Basis</TableHead>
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
                      <TableCell className="text-muted-foreground">
                        {p.legal_basis_name ?? "---"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <div className="flex items-center justify-between border-t p-3 text-sm">
                <span className="text-muted-foreground">
                  {offset + 1}--{Math.min(offset + PAGE_SIZE, data.total)} of {data.total}
                </span>
                <div className="flex gap-2">
                  <button
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                    className="rounded border px-3 py-1 disabled:opacity-30"
                  >
                    Prev
                  </button>
                  <button
                    disabled={offset + PAGE_SIZE >= data.total}
                    onClick={() => setOffset(offset + PAGE_SIZE)}
                    className="rounded border px-3 py-1 disabled:opacity-30"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <HowToRead
        items={[
          "Regulatory parameters come from legal texts and are not estimated -- click the legal basis to see the source.",
          "Behavioural parameters are calibrated using Black-it (Bank of Italy) Bayesian estimation against observed data.",
          "Structural parameters (like the capital-output ratio) come from national accounts and are jurisdiction-specific.",
          "In publication mode, exact numerical values are hidden. The parameter name, type, and legal source remain visible.",
        ]}
      />

      <EconomicsPanel
        content="Basel III's 0% risk weight for sovereign bonds is not a market assessment of safety -- it is a regulatory construction. This single parameter means banks can hold unlimited government debt without consuming capital, creating a structural demand that exists regardless of fiscal fundamentals. GUHMM traces every such parameter to its legal source, making the model's assumptions transparent and auditable."
        citation="Basel Committee on Banking Supervision (2017), Basel III: Finalising post-crisis reforms, BCBS d424."
        equation="CET1 ratio = Equity / RWA, where sovereign bonds contribute 0% to RWA"
      />
    </ChapterWrapper>
  );
}
