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
import { useLegalBases } from "@/hooks/use-ontology";

const PAGE_SIZE = 50;

export function LegalPage() {
  const [offset, setOffset] = useState(0);
  const [jurisdiction, setJurisdiction] = useState<string | undefined>();
  const [docType, setDocType] = useState<string | undefined>();

  const { data, isLoading } = useLegalBases({
    jurisdiction,
    document_type: docType,
    offset,
    limit: PAGE_SIZE,
  });

  return (
    <ChapterWrapper chapterPath="/legal">
      {/* Filters */}
      <div className="flex items-center gap-3">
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
          <option value="INTL">INTL</option>
        </Select>
        <Select
          value={docType ?? ""}
          onChange={(e) => { setDocType(e.target.value || undefined); setOffset(0); }}
          className="w-44"
        >
          <option value="">All types</option>
          <option value="regulation">regulation</option>
          <option value="legislation">legislation</option>
          <option value="directive">directive</option>
          <option value="standard">standard</option>
          <option value="guidance">guidance</option>
        </Select>
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <Skeleton className="m-4 h-48" />
          ) : !data || data.legal_bases.length === 0 ? (
            <p className="p-4 text-sm text-muted-foreground">No legal bases found.</p>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Citation</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Jurisdiction</TableHead>
                    <TableHead>Effective Date</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.legal_bases.map((lb) => (
                    <TableRow key={lb.id}>
                      <TableCell>
                        <Link
                          to={`/legal/${lb.id}`}
                          className="text-primary hover:underline"
                        >
                          {lb.name}
                        </Link>
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {lb.citation ?? "---"}
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary">{lb.document_type}</Badge>
                      </TableCell>
                      <TableCell>{lb.jurisdiction}</TableCell>
                      <TableCell className="text-muted-foreground">
                        {lb.effective_date ?? "---"}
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
          "Each legal basis is a specific regulatory document or legislative act that governs model parameters.",
          "Click any legal basis to see which parameters it underpins and links to the source document.",
          "Regulations set binding rules; directives require national transposition; standards are technical guidelines.",
          "INTL jurisdiction means international standards (Basel Committee, FSB, IOSCO) applied across all countries.",
        ]}
      />

      <EconomicsPanel
        content="Pistor (2019) argues that capital is 'coded' by law -- legal rules determine which assets count as safe, liquid, and privileged. GUHMM makes this coding computationally explicit: every parameter traces back to its legal source, and the model can simulate what happens when a specific legal rule changes. This is the foundation of the sovereign privilege stack -- not a market outcome, but a legal construction."
        citation="Pistor, K. (2019), The Code of Capital: How the Law Creates Wealth and Inequality, Princeton University Press."
      />
    </ChapterWrapper>
  );
}
