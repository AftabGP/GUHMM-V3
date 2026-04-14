import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table, TableHeader, TableBody, TableRow, TableHead, TableCell,
} from "@/components/ui/table";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { HowToRead } from "@/components/education/how-to-read";
import { useOntologySummary, useInstitutions } from "@/hooks/use-ontology";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
} from "recharts";

const TIER_DESCRIPTIONS: Record<number, string> = {
  1: "Central banks and monetary authorities",
  2: "Banking regulators and supervisors",
  3: "Securities regulators",
  4: "Insurance regulators",
  5: "International financial institutions",
  6: "Sovereign debt issuers",
  7: "G-SIB banks (29 individually modelled)",
  8: "Central counterparties (CCPs)",
  9: "Swap execution facilities and exchanges",
  10: "Insurance companies",
  11: "Pension funds",
  12: "Money market funds",
  13: "Asset managers and sovereign wealth funds",
  14: "Real estate (REITs, servicers, mortgage insurers)",
  15: "FX desks and cross-currency products",
  16: "Production network (20 ISIC sectors x 7 jurisdictions)",
  17: "Climate, carbon markets, OFC authorities, sanctions",
};

const PAGE_SIZE = 50;

export function OntologyPage() {
  const [offset, setOffset] = useState(0);
  const [tier, setTier] = useState<number | undefined>();
  const [jurisdiction, setJurisdiction] = useState<string | undefined>();
  const [instType, setInstType] = useState<string | undefined>();
  const [gsibs, setGsibs] = useState<boolean | undefined>();
  const [search, setSearch] = useState("");

  const summary = useOntologySummary();
  const institutions = useInstitutions({
    tier,
    jurisdiction,
    institution_type: instType,
    is_gsib: gsibs,
    search: search || undefined,
    offset,
    limit: PAGE_SIZE,
  });

  return (
    <ChapterWrapper chapterPath="/ontology">
      {/* Tier distribution chart */}
      {summary.data && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Institutions by Regulatory Tier</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart
                data={Object.entries(summary.data.institutions_by_tier)
                  .map(([t, c]) => ({
                    tier: `T${t}`,
                    count: c,
                    desc: TIER_DESCRIPTIONS[Number(t)] ?? "",
                  }))
                  .sort((a, b) =>
                    a.tier.localeCompare(b.tier, undefined, { numeric: true }),
                  )}
              >
                <XAxis dataKey="tier" stroke="#a1a1aa" fontSize={11} />
                <YAxis stroke="#a1a1aa" fontSize={11} />
                <Tooltip
                  contentStyle={{ background: "#18181b", border: "1px solid #27272a" }}
                  formatter={(value, _name, entry) => {
                    const p = entry.payload as Record<string, string | number>;
                    return [`${value} institutions`, p.desc];
                  }}
                />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
            <HowToRead
              items={[
                "Each bar represents one regulatory tier, from Tier 1 (central banks) to Tier 17 (climate/sanctions).",
                "Tier 7 contains the 29 G-SIBs — each modelled individually with FSB bucket-specific surcharges.",
                "Tier 16 is the largest: 20 ISIC sectors across 7 jurisdictions (140 entities) forming the production network.",
                "Hover over any bar to see the tier description and institution count.",
              ]}
            />
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <Input
          placeholder="Search name or acronym..."
          value={search}
          onChange={(e) => { setSearch(e.target.value); setOffset(0); }}
          className="w-56"
        />
        <Select
          value={tier?.toString() ?? ""}
          onChange={(e) => { setTier(e.target.value ? Number(e.target.value) : undefined); setOffset(0); }}
          className="w-32"
        >
          <option value="">All tiers</option>
          {Array.from({ length: 17 }, (_, i) => i + 1).map((t) => (
            <option key={t} value={t}>Tier {t}</option>
          ))}
        </Select>
        <Select
          value={jurisdiction ?? ""}
          onChange={(e) => { setJurisdiction(e.target.value || undefined); setOffset(0); }}
          className="w-32"
        >
          <option value="">All jur.</option>
          {summary.data &&
            Object.keys(summary.data.institutions_by_jurisdiction)
              .sort()
              .map((j) => <option key={j} value={j}>{j}</option>)}
        </Select>
        <Select
          value={instType ?? ""}
          onChange={(e) => { setInstType(e.target.value || undefined); setOffset(0); }}
          className="w-44"
        >
          <option value="">All types</option>
          {summary.data &&
            Object.keys(summary.data.institutions_by_type)
              .sort()
              .map((t) => <option key={t} value={t}>{t}</option>)}
        </Select>
        <label className="flex items-center gap-1 text-sm text-muted-foreground">
          <input
            type="checkbox"
            checked={gsibs === true}
            onChange={(e) => { setGsibs(e.target.checked ? true : undefined); setOffset(0); }}
          />
          G-SIBs only
        </label>
      </div>

      {/* Institution table */}
      <Card>
        <CardContent className="p-0">
          {institutions.isLoading ? (
            <Skeleton className="m-4 h-64" />
          ) : !institutions.data || institutions.data.institutions.length === 0 ? (
            <p className="p-4 text-sm text-muted-foreground">No institutions found.</p>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Acronym</TableHead>
                    <TableHead>Name</TableHead>
                    <TableHead>Tier</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Jurisdiction</TableHead>
                    <TableHead>G-SIB</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {institutions.data.institutions.map((inst) => (
                    <TableRow key={inst.id}>
                      <TableCell>
                        <Link
                          to={`/ontology/institutions/${inst.id}`}
                          className="font-medium text-primary hover:underline"
                        >
                          {inst.acronym}
                        </Link>
                      </TableCell>
                      <TableCell>{inst.name}</TableCell>
                      <TableCell>
                        <span title={TIER_DESCRIPTIONS[inst.tier] ?? ""}>{inst.tier}</span>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary">{inst.institution_type}</Badge>
                      </TableCell>
                      <TableCell>{inst.jurisdiction}</TableCell>
                      <TableCell>
                        {inst.is_gsib ? <Badge>B{inst.gsib_bucket}</Badge> : "---"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <div className="flex items-center justify-between border-t p-3 text-sm">
                <span className="text-muted-foreground">
                  {offset + 1}--{Math.min(offset + PAGE_SIZE, institutions.data.total)} of{" "}
                  {institutions.data.total}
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
                    disabled={offset + PAGE_SIZE >= institutions.data.total}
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

      <EconomicsPanel
        content="The institutional taxonomy follows Pozsar's (2012) mapping of the shadow banking system, extended to cover the full regulatory hierarchy from central banks through to money market funds. Each institution's regulatory classification determines its balance sheet constraints, permitted activities, and supervisory relationships — creating the structural architecture within which financial crises emerge."
        citation='Pozsar, Z. (2012), "Institutional Cash Pools and the Triffin Dilemma of the U.S. Banking System", IMF Working Paper 12/190.'
      />
    </ChapterWrapper>
  );
}
