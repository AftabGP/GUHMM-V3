/**
 * Validation Dashboard — Sprint 37.
 *
 * Batting average hero, crisis timeline, benchmark comparison chart,
 * cross-validation heatmap, per-crisis drill-down cards.
 *
 * References: Fagiolo et al. (2007), Drehmann & Juselius (2014).
 */
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  useBattingAverage,
  useBenchmarkComparison,
  useCrossValidationMatrix,
  useComputeStatus,
  useStartCampaign,
} from "@/hooks/use-validation";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import type { CrisisResultResponse } from "@/lib/api";

export function ValidationDashboardPage() {
  const batting = useBattingAverage();
  const benchmarks = useBenchmarkComparison();
  const matrix = useCrossValidationMatrix();
  const compute = useComputeStatus();
  const startMutation = useStartCampaign();

  const noCampaign =
    batting.isError && benchmarks.isError && matrix.isError;

  return (
    <ChapterWrapper chapterPath="/validation">

      {noCampaign && (
        <Card>
          <CardContent className="py-8 text-center">
            <p className="mb-4 text-muted-foreground">
              No validation campaign has been run yet.
            </p>
            <button
              onClick={() => startMutation.mutate({ n_replications: 50 })}
              disabled={startMutation.isPending}
              className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
            >
              {startMutation.isPending ? "Running..." : "Start Campaign"}
            </button>
            {startMutation.isSuccess && (
              <p className="mt-2 text-sm text-green-400">
                {startMutation.data.message}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {/* Batting Average Hero */}
      {batting.data && <BattingAverageHero data={batting.data} />}
      {batting.isLoading && <Skeleton className="h-32 w-full" />}

      {/* Compute Status */}
      {compute.data && <ComputeStatusCard data={compute.data} />}

      {/* Benchmark Comparison Chart */}
      {benchmarks.data && (
        <BenchmarkComparisonChart crises={benchmarks.data.per_crisis} />
      )}
      {benchmarks.isLoading && <Skeleton className="h-80 w-full" />}

      {/* Cross-Validation Matrix */}
      {matrix.data && <CrossValidationHeatmap data={matrix.data} />}

      {/* Per-Crisis Cards */}
      {benchmarks.data && (
        <CrisisResultCards crises={benchmarks.data.per_crisis} />
      )}

      <EconomicsPanel
        content="Out-of-sample validation against historical crises is the gold standard for agent-based models (Fagiolo et al. 2007). GUHMM follows Drehmann & Juselius (2014) in requiring models to beat naive benchmarks (random walk, AR(1), unconditional mean) on each episode before claiming predictive power. The cross-validation matrix reveals whether parameters calibrated on one crisis transfer to others -- the acid test for structural versus statistical models."
        citation='Fagiolo, G., Moneta, A. & Windrum, P. (2007), "A Critical Guide to Empirical Validation of Agent-Based Models in Economics", Computational Economics, 30(3):195-226.'
      />
    </ChapterWrapper>
  );
}

function BattingAverageHero({
  data,
}: {
  data: {
    batting_average: number;
    scenarios_evaluated: number;
    wins: number;
    losses: number;
    auroc: number;
    aggregate_crps: number;
    confidence_interval: [number, number];
  };
}) {
  const pct = (data.batting_average * 100).toFixed(1);
  const ci = data.confidence_interval;

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
      <Card className="sm:col-span-2">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Batting Average
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-4xl font-bold">
            {data.wins}/{data.scenarios_evaluated}
          </div>
          <p className="text-sm text-muted-foreground">
            {pct}% crises predicted (95% CI: {(ci[0] * 100).toFixed(0)}%–
            {(ci[1] * 100).toFixed(0)}%)
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            AUROC
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-3xl font-bold">{data.auroc.toFixed(3)}</div>
          <p className="text-xs text-muted-foreground">
            BIS target: 0.85 | ECB: 0.88
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Mean CRPS
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-3xl font-bold">
            {data.aggregate_crps.toFixed(4)}
          </div>
          <p className="text-xs text-muted-foreground">Lower = better</p>
        </CardContent>
      </Card>
    </div>
  );
}

function ComputeStatusCard({
  data,
}: {
  data: {
    cpu_threads: number;
    gpu_available: boolean;
    gpu_name: string;
    parallelism_mode: string;
    estimated_speedup: string;
  };
}) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">Compute Environment</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-wrap gap-4 text-sm">
        <div>
          <span className="text-muted-foreground">CPU threads:</span>{" "}
          {data.cpu_threads}
        </div>
        <div>
          <span className="text-muted-foreground">GPU:</span>{" "}
          {data.gpu_available ? data.gpu_name : "CPU-only"}
        </div>
        <div>
          <span className="text-muted-foreground">Mode:</span>{" "}
          {data.parallelism_mode}
        </div>
        <div>
          <span className="text-muted-foreground">Speedup:</span>{" "}
          {data.estimated_speedup}
        </div>
      </CardContent>
    </Card>
  );
}

function BenchmarkComparisonChart({
  crises,
}: {
  crises: CrisisResultResponse[];
}) {
  const chartData = crises.map((c) => ({
    name: c.scenario_id.length > 12 ? c.scenario_id.slice(0, 12) + "..." : c.scenario_id,
    GUHMM: Number(c.guhmm_rmse.toFixed(4)),
    "Random Walk": Number(c.rw_rmse.toFixed(4)),
    "AR(1)": Number(c.ar1_rmse.toFixed(4)),
    Mean: Number(c.mean_rmse.toFixed(4)),
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>GUHMM vs Benchmark Models (RMSE)</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={350}>
          <BarChart data={chartData} margin={{ bottom: 60 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis
              dataKey="name"
              angle={-45}
              textAnchor="end"
              fontSize={10}
              stroke="#888"
            />
            <YAxis stroke="#888" fontSize={11} />
            <Tooltip
              contentStyle={{ backgroundColor: "#1a1a2e", border: "1px solid #333" }}
            />
            <Legend />
            <Bar dataKey="GUHMM" fill="#3b82f6" />
            <Bar dataKey="Random Walk" fill="#6b7280" />
            <Bar dataKey="AR(1)" fill="#f59e0b" />
            <Bar dataKey="Mean" fill="#ef4444" />
          </BarChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}

function CrossValidationHeatmap({
  data,
}: {
  data: {
    matrix: number[][];
    scenario_ids: string[];
    n_scenarios: number;
    mean_diagonal: number;
    mean_off_diagonal: number;
  };
}) {
  const n = data.n_scenarios;
  if (n === 0) return null;

  // Find min/max for color scaling
  const flat = data.matrix.flat().filter((v) => v < 1e10);
  const minVal = Math.min(...flat);
  const maxVal = Math.max(...flat);
  const range = maxVal - minVal || 1;

  function cellColor(val: number): string {
    const t = Math.min(1, Math.max(0, (val - minVal) / range));
    const r = Math.round(59 + t * 180);
    const g = Math.round(130 - t * 80);
    const b = Math.round(246 - t * 200);
    return `rgb(${r},${g},${b})`;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Cross-Validation Matrix ({n}x{n})
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="mb-2 flex gap-4 text-xs text-muted-foreground">
          <span>Diagonal mean: {data.mean_diagonal.toFixed(4)}</span>
          <span>Off-diagonal mean: {data.mean_off_diagonal.toFixed(4)}</span>
        </div>
        <div className="overflow-x-auto">
          <div
            className="grid gap-px"
            style={{
              gridTemplateColumns: `80px repeat(${n}, minmax(24px, 1fr))`,
            }}
          >
            {/* Header row */}
            <div />
            {data.scenario_ids.map((id) => (
              <div
                key={id}
                className="truncate px-1 text-center text-[9px] text-muted-foreground"
                title={id}
              >
                {id.slice(0, 6)}
              </div>
            ))}
            {/* Data rows */}
            {data.matrix.map((row, i) => (
              <>
                <div
                  key={`label-${i}`}
                  className="truncate text-right text-[9px] text-muted-foreground pr-1"
                  title={data.scenario_ids[i]}
                >
                  {data.scenario_ids[i]?.slice(0, 10)}
                </div>
                {row.map((val, j) => (
                  <div
                    key={`${i}-${j}`}
                    className="flex h-6 items-center justify-center text-[8px] font-mono"
                    style={{ backgroundColor: cellColor(val) }}
                    title={`${data.scenario_ids[i]} -> ${data.scenario_ids[j]}: ${val.toFixed(4)}`}
                  >
                    {n <= 10 ? val.toFixed(2) : ""}
                  </div>
                ))}
              </>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function CrisisResultCards({
  crises,
}: {
  crises: CrisisResultResponse[];
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Per-Crisis Results</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {crises.map((c) => (
            <Card key={c.scenario_id} className="border-border/50">
              <CardContent className="p-3">
                <div className="mb-1 flex items-center justify-between">
                  <span className="text-sm font-medium">{c.scenario_id}</span>
                  <Badge
                    variant={c.pass_verdict ? "default" : c.guhmm_wins ? "secondary" : "destructive"}
                  >
                    {c.pass_verdict ? "PASS" : c.guhmm_wins ? "PARTIAL" : "FAIL"}
                  </Badge>
                </div>
                <div className="grid grid-cols-2 gap-1 text-xs text-muted-foreground">
                  <div>GUHMM: {c.guhmm_rmse.toFixed(4)}</div>
                  <div>RW: {c.rw_rmse.toFixed(4)}</div>
                  <div>AR(1): {c.ar1_rmse.toFixed(4)}</div>
                  <div>Mean: {c.mean_rmse.toFixed(4)}</div>
                  <div>CRPS: {c.crps_score.toFixed(4)}</div>
                  <div>Cohen d: {c.cohens_d.toFixed(2)}</div>
                  <div>DM p: {c.dm_pvalue.toFixed(3)}</div>
                  <div>Best: {c.best_model}</div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
