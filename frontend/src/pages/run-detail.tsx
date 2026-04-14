import { useParams, Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table, TableHeader, TableBody, TableRow, TableHead, TableCell,
} from "@/components/ui/table";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { HowToRead } from "@/components/education/how-to-read";
import { Tip } from "@/components/education/tip";
import {
  useRunDetail, useAnalysis, useBenchmarks, useEvents,
} from "@/hooks/use-runs";
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from "recharts";
import { ArrowLeft } from "lucide-react";

export function RunDetailPage() {
  const { runId } = useParams<{ runId: string }>();
  const run = useRunDetail(runId ?? "");
  const analysis = useAnalysis(runId ?? "");
  const benchmarks = useBenchmarks(runId ?? "");
  const events = useEvents(runId ?? "");

  if (!runId) return null;

  return (
    <ChapterWrapper
      chapterPath="/runs"
      parentPath="/runs"
      fallbackTitle={`Run ${runId.slice(0, 8)}...`}
      whatThisShows="Full details of a single simulation run: metadata, SFC verification status, time series output, events, and benchmark comparisons."
      whyItMatters="Every run is a controlled experiment. The SFC verification confirms that every financial asset remained someone's liability at every time step -- the fundamental accounting identity that DSGE models do not enforce."
    >
      <Link
        to="/runs"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> Back to runs
      </Link>

      {run.isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : run.data ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Card>
            <CardHeader><CardTitle className="text-sm">Metadata</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <p><span className="text-muted-foreground">Type:</span> {run.data.run_type}</p>
              <p><span className="text-muted-foreground">Timestamp:</span> {run.data.timestamp_utc}</p>
              <p><span className="text-muted-foreground">Wall clock:</span> {run.data.wall_clock_seconds.toFixed(2)}s</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">
                SFC Verification
                <Tip text="Stock-Flow Consistency check: verifies that Assets - Liabilities = Net Worth for every agent at every time step. A failure here means a balance sheet accounting error -- a bug, not a feature." />
              </CardTitle>
            </CardHeader>
            <CardContent>
              {run.data.sfc_verification.all_steps_passed ? (
                <Badge>All steps passed</Badge>
              ) : (
                <Badge variant="destructive">SFC failure</Badge>
              )}
              <p className="mt-2 text-xs text-muted-foreground">
                Max imbalance: {String(run.data.sfc_verification.max_imbalance ?? "N/A")}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">
                Integrity
                <Tip text="SHA-256 cryptographic hash of the simulation output. Any change to the data changes the hash, providing tamper-evidence." />
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs">
              <p className="break-all text-muted-foreground">
                SHA-256: {String(run.data.integrity.sha256 ?? "N/A")}
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Time series chart */}
      {analysis.data?.time_series && Object.keys(analysis.data.time_series).length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-sm">Time Series</CardTitle></CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart
                data={(() => {
                  const ts = analysis.data.time_series as Record<string, number[]>;
                  const keys = Object.keys(ts);
                  if (keys.length === 0) return [];
                  const len = (ts[keys[0]] ?? []).length;
                  return Array.from({ length: len }, (_, i) => {
                    const point: Record<string, number> = { quarter: i + 1 };
                    for (const k of keys) point[k] = (ts[k] ?? [])[i] ?? 0;
                    return point;
                  });
                })()}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis dataKey="quarter" stroke="#a1a1aa" fontSize={12} />
                <YAxis stroke="#a1a1aa" fontSize={12} />
                <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #27272a" }} />
                {Object.keys(analysis.data.time_series as Record<string, unknown>).map((key, i) => (
                  <Line
                    key={key}
                    type="monotone"
                    dataKey={key}
                    stroke={["#3b82f6", "#10b981", "#f59e0b", "#ef4444"][i % 4]}
                    dot={false}
                    strokeWidth={1.5}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
            <HowToRead
              items={[
                "X-axis: quarters (1 quarter = 3 months). 80 quarters = 20 years.",
                "Each coloured line tracks a different metric (GDP, credit, yields, etc.).",
                "Look for turning points: where growth becomes contraction, or yields spike.",
              ]}
            />
          </CardContent>
        </Card>
      )}

      {/* Events */}
      {events.data && events.data.events.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-sm">Events ({events.data.total})</CardTitle></CardHeader>
          <CardContent>
            <p className="mb-2 text-xs text-muted-foreground">
              Simulation events: stress triggers, regime changes, swap line activations, forced sales.
            </p>
            <div className="max-h-64 space-y-1 overflow-y-auto">
              {events.data.events.map((ev, i) => (
                <div key={i} className="flex items-center gap-2 text-xs">
                  <span className="w-8 text-right text-muted-foreground">Q{ev.quarter}</span>
                  <Badge variant="outline">{ev.event_type}</Badge>
                  {ev.agent_type && (
                    <span className="text-muted-foreground">{ev.agent_type}</span>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Benchmarks */}
      {benchmarks.data && benchmarks.data.benchmarks.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Benchmarks
              <Tip text="GUHMM compared against standard models: Random Walk, AR(1), and mean baselines. If GUHMM cannot beat a random walk, its structural complexity adds no value." />
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Model</TableHead>
                  <TableHead>Metric</TableHead>
                  <TableHead>GUHMM</TableHead>
                  <TableHead>Benchmark</TableHead>
                  <TableHead>Diff</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {benchmarks.data.benchmarks.map((b, i) => (
                  <TableRow key={i}>
                    <TableCell>{b.benchmark_model}</TableCell>
                    <TableCell>{b.metric_name}</TableCell>
                    <TableCell>{b.guhmm_value?.toFixed(4) ?? "---"}</TableCell>
                    <TableCell>{b.benchmark_value?.toFixed(4) ?? "---"}</TableCell>
                    <TableCell>{b.difference?.toFixed(4) ?? "---"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </ChapterWrapper>
  );
}
