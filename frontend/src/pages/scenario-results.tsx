import { useParams, useNavigate } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { HowToRead } from "@/components/education/how-to-read";
import { useJobResults, useJobTrajectories } from "@/hooks/use-scenarios";
import {
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Area,
  AreaChart,
} from "recharts";

const VERDICT_COLORS: Record<string, string> = {
  pass: "bg-green-500/10 text-green-400",
  partial: "bg-yellow-500/10 text-yellow-400",
  fail: "bg-red-500/10 text-red-400",
  error: "bg-red-500/10 text-red-400",
  pending: "bg-muted text-muted-foreground",
};

const STAGE_ICONS: Record<string, string> = {
  loading: "1",
  fetching: "2",
  aligning: "3",
  calibrating: "4",
  simulating: "5",
  validating: "6",
  storing: "7",
};

/** Build chart data from percentile bands for a given metric. */
function buildTrajectoryChart(
  bands: Record<string, number[]>,
  quarters: number,
) {
  const data = [];
  for (let q = 0; q < quarters; q++) {
    data.push({
      quarter: q + 1,
      p5: bands.p5?.[q],
      p25: bands.p25?.[q],
      p50: bands.p50?.[q],
      p75: bands.p75?.[q],
      p95: bands.p95?.[q],
    });
  }
  return data;
}

export function ScenarioResultsPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const navigate = useNavigate();
  const { data: result, isLoading } = useJobResults(jobId);
  const { data: trajectories } = useJobTrajectories(jobId);

  if (isLoading) {
    return (
      <ChapterWrapper
        chapterPath="/scenarios"
        parentPath="/scenarios"
        fallbackTitle="Loading..."
      >
        <Skeleton className="h-10 w-64" />
        <div className="grid grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
        <Skeleton className="h-64" />
      </ChapterWrapper>
    );
  }

  if (!result) {
    return (
      <ChapterWrapper
        chapterPath="/scenarios"
        parentPath="/scenarios"
        fallbackTitle="Job Not Found"
      >
        <button
          onClick={() => navigate("/scenarios")}
          className="text-sm text-primary hover:underline"
        >
          Back to Scenario Runner
        </button>
      </ChapterWrapper>
    );
  }

  // Primary trajectory metrics to show
  const primaryMetrics = ["gdp", "credit", "bond_yield", "cet1_ratio"];
  const availableMetrics = trajectories
    ? Object.keys(trajectories.metrics)
    : [];

  return (
    <ChapterWrapper
      chapterPath="/scenarios"
      parentPath="/scenarios"
      fallbackTitle={result.scenario_name}
      whatThisShows="Results from the 7-stage scenario pipeline: data loading, fetching, alignment, calibration, simulation, validation, and storage. Each acceptance criterion is evaluated and the trajectory shows percentile bands from Monte Carlo replications."
      whyItMatters="Pre-registered acceptance criteria prevent post-hoc rationalization. The model either passes or fails each criterion -- there is no moving the goalposts after seeing results."
    >
      <div className="flex items-center justify-between">
        <Badge className={`text-base px-3 py-1 ${VERDICT_COLORS[result.overall_verdict] ?? ""}`}>
          {result.overall_verdict.toUpperCase()}
        </Badge>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="pt-4">
            <p className="text-xs text-muted-foreground">Criteria</p>
            <p className="text-2xl font-bold">
              {result.pass_count}/{result.total_criteria}
            </p>
            <p className="text-xs text-muted-foreground">passed</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <p className="text-xs text-muted-foreground">Wall Clock</p>
            <p className="text-2xl font-bold">{result.wall_clock_seconds.toFixed(2)}s</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <p className="text-xs text-muted-foreground">Status</p>
            <p className="text-2xl font-bold capitalize">{result.status}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <p className="text-xs text-muted-foreground">SRM Hash</p>
            <p className="text-sm font-mono truncate">{result.srm_hash.slice(0, 16)}...</p>
          </CardContent>
        </Card>
      </div>

      {/* Pipeline Stages */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Pipeline Stages</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-2">
            {result.stages.map((stage) => (
              <div
                key={stage.stage}
                className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs ${
                  stage.success ? "bg-green-500/10 text-green-400" : "bg-red-500/10 text-red-400"
                }`}
              >
                <span className="font-mono text-[10px]">{STAGE_ICONS[stage.stage] ?? "?"}</span>
                <span className="capitalize">{stage.stage}</span>
                <span className="text-[10px] opacity-60">
                  {stage.duration_seconds.toFixed(3)}s
                </span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Validation Verdicts */}
      {result.validation_verdicts.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Acceptance Criteria ({result.pass_count}/{result.total_criteria})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {result.validation_verdicts.map((v, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between rounded-md border px-3 py-2"
                >
                  <div className="flex items-center gap-2">
                    <Badge className={v.passed ? "bg-green-500/10 text-green-400" : "bg-red-500/10 text-red-400"}>
                      {v.passed ? "PASS" : "FAIL"}
                    </Badge>
                    <span className="text-sm">{v.description || v.criterion}</span>
                  </div>
                  <div className="text-xs text-muted-foreground text-right">
                    <span>Expected: {v.expected.toFixed(4)}</span>
                    <span className="mx-2">|</span>
                    <span>Actual: {v.actual.toFixed(4)}</span>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Trajectory Charts */}
      {trajectories && availableMetrics.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Trajectory Percentile Bands (p5 / p25 / p50 / p75 / p95)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {primaryMetrics
                .filter((m) => availableMetrics.includes(m))
                .map((metric) => {
                  const data = buildTrajectoryChart(
                    trajectories.metrics[metric],
                    trajectories.quarters,
                  );
                  return (
                    <div key={metric}>
                      <h4 className="text-xs font-medium text-muted-foreground mb-2 uppercase">
                        {metric.replace(/_/g, " ")}
                      </h4>
                      <ResponsiveContainer width="100%" height={200}>
                        <AreaChart data={data}>
                          <XAxis
                            dataKey="quarter"
                            tick={{ fontSize: 10 }}
                            stroke="#666"
                          />
                          <YAxis tick={{ fontSize: 10 }} stroke="#666" />
                          <Tooltip
                            contentStyle={{
                              background: "#1a1a1a",
                              border: "1px solid #333",
                              fontSize: 11,
                            }}
                          />
                          <Area
                            dataKey="p95"
                            stroke="none"
                            fill="#3b82f6"
                            fillOpacity={0.1}
                          />
                          <Area
                            dataKey="p75"
                            stroke="none"
                            fill="#3b82f6"
                            fillOpacity={0.15}
                          />
                          <Area
                            dataKey="p25"
                            stroke="none"
                            fill="#3b82f6"
                            fillOpacity={0.15}
                          />
                          <Area
                            dataKey="p5"
                            stroke="none"
                            fill="#3b82f6"
                            fillOpacity={0.1}
                          />
                          <Line
                            dataKey="p50"
                            stroke="#3b82f6"
                            strokeWidth={2}
                            dot={false}
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  );
                })}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Calibrated Parameters */}
      {Object.keys(result.calibrated_params).length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Calibrated Parameters</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
              {Object.entries(result.calibrated_params).map(([k, v]) => (
                <div key={k} className="rounded-md border px-3 py-2">
                  <p className="text-xs text-muted-foreground">{k}</p>
                  <p className="text-sm font-mono">{typeof v === "number" ? v.toFixed(4) : v}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Error display */}
      {result.error && (
        <Card className="border-red-500/20">
          <CardContent className="pt-4">
            <p className="text-sm text-red-400">{result.error}</p>
          </CardContent>
        </Card>
      )}

      <button
        onClick={() => navigate("/scenarios")}
        className="text-sm text-primary hover:underline"
      >
        Back to Scenario Runner
      </button>

      <HowToRead
        items={[
          "Pipeline stages: each must succeed (green) for a valid result. Red = that stage failed.",
          "Acceptance criteria: pre-registered before the run. PASS means within bounds; FAIL means the model missed.",
          "Trajectory bands: p5/p25/p50/p75/p95 from Monte Carlo replications. Wider bands = more uncertainty.",
          "SRM hash: cryptographic fingerprint for tamper-evidence. Any change to results changes the hash.",
        ]}
      />
    </ChapterWrapper>
  );
}
