import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { HowToRead } from "@/components/education/how-to-read";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";
import { useSystemicRisk } from "@/hooks/use-risk";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

function formatBn(v: number): string {
  if (Math.abs(v) >= 1e9) return `$${(v / 1e9).toFixed(1)}B`;
  if (Math.abs(v) >= 1e6) return `$${(v / 1e6).toFixed(0)}M`;
  return `$${v.toFixed(0)}`;
}

export function RiskDashboardPage() {
  const risk = useSystemicRisk();

  return (
    <ChapterWrapper chapterPath="/risk">

      {/* Summary cards */}
      <div className="mb-6 grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Total SRISK</CardTitle>
          </CardHeader>
          <CardContent>
            {risk.isLoading ? (
              <Skeleton className="h-12 w-full" />
            ) : risk.isError ? (
              <p className="text-sm text-destructive">Failed to load</p>
            ) : (
              <p className="text-3xl font-bold">
                {formatBn(risk.data!.total_srisk)}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>System VaR (95%)</CardTitle>
          </CardHeader>
          <CardContent>
            {risk.isLoading ? (
              <Skeleton className="h-12 w-full" />
            ) : risk.data ? (
              <p className="text-3xl font-bold">
                {formatBn(risk.data.system_var_95)}
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>G-SIBs Monitored</CardTitle>
          </CardHeader>
          <CardContent>
            {risk.isLoading ? (
              <Skeleton className="h-12 w-full" />
            ) : risk.data ? (
              <p className="text-3xl font-bold">{risk.data.srisk.length}</p>
            ) : null}
          </CardContent>
        </Card>
      </div>

      {/* SRISK bar chart */}
      {risk.data && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>SRISK by Institution (Brownlees & Engle 2017)</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={350}>
              <BarChart
                data={[...risk.data.srisk]
                  .sort((a, b) => b.srisk - a.srisk)
                  .slice(0, 15)
                  .map((e) => ({
                    name: e.institution_id,
                    srisk: e.srisk / 1e9,
                  }))}
              >
                <XAxis
                  dataKey="name"
                  stroke="#a1a1aa"
                  fontSize={11}
                  angle={-35}
                  textAnchor="end"
                  height={60}
                />
                <YAxis
                  stroke="#a1a1aa"
                  fontSize={11}
                  tickFormatter={(v: number) => `$${v.toFixed(0)}B`}
                />
                <Tooltip
                  contentStyle={{
                    background: "#18181b",
                    border: "1px solid #27272a",
                  }}
                  formatter={(v) => [`$${Number(v).toFixed(1)}B`, "SRISK"]}
                />
                <Bar dataKey="srisk" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}

      {/* SRISK table */}
      {risk.data && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>SRISK Detail</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Institution</TableHead>
                  <TableHead>Jurisdiction</TableHead>
                  <TableHead className="text-right">Equity</TableHead>
                  <TableHead className="text-right">Debt</TableHead>
                  <TableHead className="text-right">LRMES</TableHead>
                  <TableHead className="text-right">SRISK</TableHead>
                  <TableHead className="text-right">% of Total</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {[...risk.data.srisk]
                  .sort((a, b) => b.srisk - a.srisk)
                  .map((e) => (
                    <TableRow key={e.institution_id}>
                      <TableCell className="font-medium">
                        {e.institution_name}
                        <span className="ml-1 text-xs text-muted-foreground">
                          ({e.institution_id})
                        </span>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary">{e.jurisdiction}</Badge>
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {formatBn(e.equity)}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {formatBn(e.debt)}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {(e.lrmes * 100).toFixed(1)}%
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {formatBn(e.srisk)}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {(e.srisk_pct * 100).toFixed(1)}%
                      </TableCell>
                    </TableRow>
                  ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* CoVaR + MES side-by-side */}
      {risk.data && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {/* CoVaR */}
          <Card>
            <CardHeader>
              <CardTitle>CoVaR (Adrian & Brunnermeier 2016)</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Institution</TableHead>
                    <TableHead className="text-right">CoVaR 95%</TableHead>
                    <TableHead className="text-right">Delta CoVaR</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {[...risk.data.covar]
                    .sort((a, b) => b.delta_covar_95 - a.delta_covar_95)
                    .slice(0, 15)
                    .map((e) => (
                      <TableRow key={e.institution_id}>
                        <TableCell className="text-sm">
                          {e.institution_name}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {(e.covar_95 * 100).toFixed(2)}%
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {(e.delta_covar_95 * 100).toFixed(2)}%
                        </TableCell>
                      </TableRow>
                    ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          {/* MES */}
          <Card>
            <CardHeader>
              <CardTitle>MES (Acharya et al. 2017)</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Institution</TableHead>
                    <TableHead className="text-right">MES</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {[...risk.data.mes]
                    .sort((a, b) => b.mes - a.mes)
                    .slice(0, 15)
                    .map((e) => (
                      <TableRow key={e.institution_id}>
                        <TableCell className="text-sm">
                          {e.institution_name}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {(e.mes * 100).toFixed(2)}%
                        </TableCell>
                      </TableRow>
                    ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}

      <HowToRead
        items={[
          "SRISK: capital shortfall each bank would face in a 40% market decline. Higher = more systemically risky.",
          "CoVaR: system-wide VaR conditional on one bank being in distress. High delta CoVaR = that bank's failure hurts the whole system.",
          "MES: expected loss of a bank's equity on the worst days for the overall market. High MES = bank is exposed to systemic crashes.",
          "All three indicators are computed for each of the 29 individually-modelled G-SIBs.",
        ]}
      />

      <EconomicsPanel
        content="SRISK (Brownlees & Engle 2017) estimates the capital a bank would need to raise during a crisis. CoVaR (Adrian & Brunnermeier 2016) measures the system's Value-at-Risk conditional on one bank being in distress. MES (Acharya et al. 2017) captures each bank's marginal contribution to aggregate risk. Together, these three measures provide complementary views of systemic risk -- size-based, contagion-based, and exposure-based."
        citation='Brownlees, C. & Engle, R. (2017), "SRISK: A Conditional Capital Shortfall Measure of Systemic Risk", Review of Financial Studies, 30(1):48-79.'
      />
    </ChapterWrapper>
  );
}
