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
import { useRuns } from "@/hooks/use-runs";

const PAGE_SIZE = 20;

export function RunsPage() {
  const [offset, setOffset] = useState(0);
  const [runType, setRunType] = useState<string | undefined>();
  const { data, isLoading } = useRuns(offset, PAGE_SIZE, runType);

  return (
    <ChapterWrapper chapterPath="/runs">
      {/* Filter */}
      <div className="flex items-center gap-4">
        <Select
          value={runType ?? ""}
          onChange={(e) => { setRunType(e.target.value || undefined); setOffset(0); }}
          className="w-48"
        >
          <option value="">All types</option>
          <option value="single">single</option>
          <option value="monte_carlo">monte_carlo</option>
          <option value="multi_country">multi_country</option>
        </Select>
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <Skeleton className="m-4 h-48" />
          ) : !data || data.runs.length === 0 ? (
            <div className="p-6 text-center">
              <p className="text-sm text-muted-foreground">
                No simulation runs recorded yet.
              </p>
              <p className="mt-2 text-xs text-muted-foreground">
                This page populates after running the Julia simulation engine.
                Each run produces a permanent, tamper-evident record with a
                SHA-256 integrity hash and RFC 3161 timestamp.
              </p>
            </div>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Run ID</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Quarters</TableHead>
                    <TableHead>Seed</TableHead>
                    <TableHead>Time (s)</TableHead>
                    <TableHead>Timestamp</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.runs.map((run) => (
                    <TableRow key={run.run_id}>
                      <TableCell>
                        <Link
                          to={`/runs/${run.run_id}`}
                          className="text-primary hover:underline"
                        >
                          {run.run_id.slice(0, 8)}...
                        </Link>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary">{run.run_type}</Badge>
                      </TableCell>
                      <TableCell>{run.quarters}</TableCell>
                      <TableCell>{run.seed}</TableCell>
                      <TableCell>{run.wall_clock_seconds.toFixed(2)}</TableCell>
                      <TableCell className="text-muted-foreground">
                        {run.timestamp_utc}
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
          "Run ID: unique identifier (UUID). Click to see full details, time series, and validation results.",
          "Type: 'single' is one simulation, 'monte_carlo' runs many replications, 'multi_country' simulates 20 countries.",
          "Quarters: simulation time horizon (80 quarters = 20 years).",
          "Seed: random number seed for reproducibility. Same seed = same results.",
          "Time: wall clock execution time. Monte Carlo runs are CPU-parallelised.",
        ]}
      />

      <EconomicsPanel
        content="Following Good Laboratory Practice (OECD 1998), every simulation is a controlled experiment with a permanent record. The Layer 4 registry is the chronological spine of the evidence system -- it tracks every run, links it to validation exercises (VAL-XXX), and maintains parameter evolution across iterations. The AER replication standard requires that any researcher should be able to reproduce results given the same seed and code version."
        citation="OECD (1998), OECD Principles on Good Laboratory Practice, ENV/MC/CHEM(98)17."
      />
    </ChapterWrapper>
  );
}
