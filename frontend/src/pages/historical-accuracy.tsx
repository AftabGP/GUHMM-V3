/**
 * Historical Accuracy — Sprint 40.
 *
 * 6-panel accuracy dashboard:
 *   1. AUROC hero card (H1: AUROC > 0.80)
 *   2. Benchmark comparison bar chart (GUHMM vs BIS vs ECB vs baselines)
 *   3. Per-crisis heatmap (23 episodes: predicted prob, actual, pass/fail)
 *   4. Channel decomposition stacked bar (H5: ablation study)
 *   5. Model evolution line chart (sprint-by-sprint AUROC)
 *   6. Contagion diagnostics (Forbes-Rigobon, PC1, hierarchy tax)
 *
 * References: Drehmann & Tsatsaronis (2014), Lang et al. (2019),
 *             Forbes & Rigobon (2002), DeLong et al. (1988), Rey (2015).
 */
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  Legend,
  ReferenceLine,
} from "recharts";
import {
  useAccuracyReport,
  useAccuracyAUROCComparison,
  useAccuracyPerCrisis,
  useAccuracyChannelDecomposition,
  useAccuracyModelEvolution,
  useAccuracyContagionDiagnostics,
} from "@/hooks/use-accuracy";
import type {
  AccuracyReportResponse,
  AccuracyAUROCComparisonResponse,
  AccuracyCrisisResponse,
  AccuracyChannelAblation,
  AccuracyModelEvolutionResponse,
  AccuracyContagionDiagnosticsResponse,
} from "@/lib/api";

const verdictExplainers: Record<string, string> = {
  AUROC:
    "Area Under the ROC Curve — measures how well the model separates crises from non-crises. 0.50 = random guessing, 1.00 = perfect. Above 0.80 is considered strong.",
  "DeLong test":
    "A statistical test (DeLong et al. 1988) comparing two AUROC values to see if one model is significantly better than another. p < 0.05 means the difference is real, not due to chance.",
  "Forbes-Rigobon":
    "Tests whether co-movement between markets during a crisis is genuine contagion or just normal interdependence amplified by volatility (Forbes & Rigobon 2002).",
  "Global cycle PC1":
    "The first principal component of cross-country return correlations. If it explains > 25% of variance, there is a single global financial cycle (Rey 2015).",
  "Hierarchy tax":
    "The extra borrowing cost paid by emerging markets compared to C6 swap line countries, measured in basis points. Should correlate with real-world EMBI+ spreads.",
};

function Tip({ term }: { term: string }) {
  const text = verdictExplainers[term];
  if (!text) return null;
  return (
    <span className="relative ml-1 inline-block cursor-help group">
      <span className="text-xs text-muted-foreground">[?]</span>
      <span className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-1 hidden w-64 -translate-x-1/2 rounded bg-popover p-2 text-xs text-popover-foreground shadow-lg group-hover:block">
        {text}
      </span>
    </span>
  );
}

function verdictBadge(verdict: string) {
  const v = verdict.toLowerCase();
  if (v.includes("pass") || v.includes("confirmed") || v.includes("strong"))
    return <Badge variant="default">{verdict}</Badge>;
  if (v.includes("marginal") || v.includes("partial"))
    return <Badge variant="secondary">{verdict}</Badge>;
  return <Badge variant="destructive">{verdict}</Badge>;
}

export function HistoricalAccuracyPage() {
  const report = useAccuracyReport();
  const comparison = useAccuracyAUROCComparison();
  const perCrisis = useAccuracyPerCrisis();
  const channels = useAccuracyChannelDecomposition();
  const evolution = useAccuracyModelEvolution();
  const contagion = useAccuracyContagionDiagnostics();

  const isLoading =
    report.isLoading ||
    comparison.isLoading ||
    perCrisis.isLoading ||
    channels.isLoading ||
    evolution.isLoading ||
    contagion.isLoading;

  return (
    <ChapterWrapper chapterPath="/accuracy">

      {isLoading && (
        <div className="space-y-4">
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-64 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      )}

      {!isLoading && report.data && (
        <>
          {/* Data source honesty banner */}
          {report.data.data_source === "real" && (
            <div className="rounded-lg border border-green-500/30 bg-green-500/10 p-4 mb-4">
              <p className="text-sm text-green-400 font-medium">
                These results use real out-of-sample evaluation against historical crises.
                GUHMM simulations are calibrated on pre-crisis macro data from FRED/Yahoo Finance and
                evaluated against actual crisis outcomes. BIS benchmark computed from real credit-to-GDP data.
              </p>
            </div>
          )}
          {report.data.data_source === "partial" && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 mb-4">
              <p className="text-sm text-amber-400 font-medium">
                Partial real-data evaluation. Real macro data available from FRED/Yahoo Finance, but
                Julia simulation engine unavailable for some episodes. Results mix simulation-based and
                feature-based predictions. BIS benchmark uses real credit-to-GDP data where available.
              </p>
            </div>
          )}
          {report.data.data_source === "synthetic" && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-4 mb-4">
              <p className="text-sm text-red-400 font-medium">
                Synthetic evaluation mode. Julia simulation engine and/or macro database not available.
                Results use feature-based scoring from crisis metadata, not actual model simulations.
                These results are illustrative only and not suitable for publication.
              </p>
            </div>
          )}

          <AUROCHeroCard report={report.data} />
          {comparison.data && <BenchmarkComparison data={comparison.data} />}
          {perCrisis.data && <PerCrisisHeatmap crises={perCrisis.data} />}
          {channels.data && <ChannelDecomposition channels={channels.data} />}
          {evolution.data && <ModelEvolution data={evolution.data} />}
          {contagion.data && <ContagionDiagnostics data={contagion.data} />}
        </>
      )}

      {!isLoading && !report.data && (
        <Card>
          <CardContent className="py-8 text-center text-muted-foreground">
            Accuracy evaluation not yet computed. The engine evaluates 23
            historical crises against GUHMM predictions.
          </CardContent>
        </Card>
      )}

      <EconomicsPanel
        content="AUROC (Area Under the Receiver Operating Characteristic) measures how well a model distinguishes crises from non-crises across all possible thresholds. DeLong et al. (1988) provides the standard test for comparing two AUROCs. Forbes & Rigobon (2002) showed that naive correlation measures overstate contagion during crises due to heteroscedasticity -- GUHMM applies their adjustment to avoid this bias. The BIS credit-to-GDP gap achieves AUROC ~0.85 for banking crises (Drehmann & Tsatsaronis 2014); GUHMM targets comparable or better accuracy using structural institutional architecture rather than statistical fitting."
        citation='DeLong, E.R., DeLong, D.M. & Clarke-Pearson, D.L. (1988), "Comparing the Areas under Two or More Correlated Receiver Operating Characteristic Curves: A Nonparametric Approach", Biometrics, 44(3):837-845.'
      />
    </ChapterWrapper>
  );
}

// ── Panel 1: AUROC Hero Card ─────────────────────────────────

function AUROCHeroCard({ report }: { report: AccuracyReportResponse }) {
  const auroc4 = report.auroc_4q;
  const color =
    auroc4.auroc >= 0.85
      ? "text-green-400"
      : auroc4.auroc >= 0.80
        ? "text-yellow-400"
        : "text-red-400";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          AUROC — Crisis Prediction Accuracy
          <Tip term="AUROC" />
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-2 gap-6 sm:grid-cols-4">
          <div className="text-center">
            <div className={`text-4xl font-bold ${color}`}>
              {auroc4.auroc.toFixed(3)}
            </div>
            <div className="text-sm text-muted-foreground">4-quarter AUROC</div>
            <div className="text-xs text-muted-foreground">
              CI: [{auroc4.ci_lower.toFixed(3)}, {auroc4.ci_upper.toFixed(3)}]
            </div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold">
              {report.auroc_8q.auroc.toFixed(3)}
            </div>
            <div className="text-sm text-muted-foreground">8-quarter AUROC</div>
            <div className="text-xs text-muted-foreground">
              CI: [{report.auroc_8q.ci_lower.toFixed(3)},{" "}
              {report.auroc_8q.ci_upper.toFixed(3)}]
            </div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold">
              {(report.batting_average * 100).toFixed(0)}%
            </div>
            <div className="text-sm text-muted-foreground">Batting Average</div>
            <div className="text-xs text-muted-foreground">
              {report.staging_episodes_passed}/{report.staging_episodes_tested}{" "}
              passed
            </div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold">
              {verdictBadge(report.auroc_4q_verdict)}
            </div>
            <div className="mt-1 text-sm text-muted-foreground">H1 Verdict</div>
          </div>
        </div>
        {report.delong_vs_bis && (
          <div className="mt-4 rounded bg-muted/50 p-3 text-sm">
            <span className="font-medium">DeLong test vs BIS:</span>
            <Tip term="DeLong test" /> z ={" "}
            {report.delong_vs_bis.z_statistic.toFixed(2)}, p ={" "}
            {report.delong_vs_bis.p_value.toFixed(4)}{" "}
            {report.delong_vs_bis.significant ? (
              <Badge variant="default">Significant</Badge>
            ) : (
              <Badge variant="secondary">Not significant</Badge>
            )}
          </div>
        )}
        <div className="mt-3 grid grid-cols-3 gap-4 text-sm">
          <div>
            <span className="text-muted-foreground">Mean RMSE:</span>{" "}
            <span className="font-mono">{report.mean_rmse.toFixed(4)}</span>{" "}
            <span className="text-xs text-green-400">
              ({report.rmse_reduction_pct.toFixed(1)}% below benchmark)
            </span>
          </div>
          <div>
            <span className="text-muted-foreground">Mean CRPS:</span>{" "}
            <span className="font-mono">{report.mean_crps.toFixed(4)}</span>
          </div>
          <div>
            <span className="text-muted-foreground">Overall:</span>{" "}
            {verdictBadge(report.overall_verdict)}
          </div>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          {report.n_crises} crises across {report.n_countries} countries.
          Evaluated {report.evaluation_date} in{" "}
          {report.wall_clock_seconds.toFixed(1)}s.
        </p>
      </CardContent>
    </Card>
  );
}

// ── Panel 2: Benchmark Comparison Bar Chart ──────────────────

function BenchmarkComparison({
  data,
}: {
  data: AccuracyAUROCComparisonResponse;
}) {
  const chartData = data.models.map((m) => ({
    name: m.model.length > 20 ? m.model.slice(0, 18) + ".." : m.model,
    fullName: m.model,
    auroc_4q: m.auroc_4q,
    auroc_8q: m.auroc_8q,
    description: m.description,
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          AUROC Comparison: GUHMM vs Benchmarks
          {data.guhmm_beats_bis ? (
            <Badge variant="default">Beats BIS</Badge>
          ) : (
            <Badge variant="secondary">Below BIS</Badge>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart
            data={chartData}
            margin={{ top: 5, right: 20, bottom: 5, left: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis
              dataKey="name"
              tick={{ fill: "#a1a1aa", fontSize: 11 }}
              interval={0}
            />
            <YAxis
              domain={[0.4, 1.0]}
              tick={{ fill: "#a1a1aa", fontSize: 11 }}
            />
            <Tooltip
              contentStyle={{
                background: "#18181b",
                border: "1px solid #3f3f46",
                borderRadius: 6,
              }}
              formatter={(value, name) => [
                Number(value).toFixed(3),
                name === "auroc_4q" ? "4Q AUROC" : "8Q AUROC",
              ]}
              labelFormatter={(label, payload) => {
                const items = payload as unknown as Array<{ payload?: Record<string, string> }>;
                const item = items?.[0]?.payload;
                return item ? `${item.fullName}\n${item.description}` : String(label);
              }}
            />
            <Legend />
            <ReferenceLine y={0.5} stroke="#ef4444" strokeDasharray="5 5" label={{ value: "Random", fill: "#ef4444", fontSize: 10 }} />
            <Bar dataKey="auroc_4q" name="4Q AUROC" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            <Bar dataKey="auroc_8q" name="8Q AUROC" fill="#6366f1" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
        <p className="mt-2 text-xs text-muted-foreground">
          DeLong p-value vs BIS: {data.delong_p_value.toFixed(4)}.{" "}
          Drehmann & Tsatsaronis (2014): BIS credit gap AUROC 0.83-0.85. Lang
          et al. (2019): ECB d-SRI AUROC 0.85-0.91.
        </p>
      </CardContent>
    </Card>
  );
}

// ── Panel 3: Per-Crisis Heatmap ──────────────────────────────

function PerCrisisHeatmap({
  crises,
}: {
  crises: AccuracyCrisisResponse[];
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Per-Crisis Accuracy (23 Episodes)</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="mb-3 text-xs text-muted-foreground">
          Each row is a historical crisis dated from Reinhart & Rogoff (2009) and
          Laeven & Valencia (2018). Green = predicted correctly, red = missed.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-muted-foreground">
                <th className="pb-2 pr-3">Episode</th>
                <th className="pb-2 pr-3 text-right">
                  Predicted Prob
                  <span className="ml-1 cursor-help group relative inline-block">
                    <span className="text-xs">[?]</span>
                    <span className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-1 hidden w-48 -translate-x-1/2 rounded bg-popover p-2 text-xs shadow-lg group-hover:block">
                      The model's estimated probability of crisis before the
                      event occurred.
                    </span>
                  </span>
                </th>
                <th className="pb-2 pr-3 text-center">Actual</th>
                <th className="pb-2 pr-3 text-right">RMSE</th>
                <th className="pb-2 pr-3 text-right">CRPS</th>
                <th className="pb-2 text-center">Verdict</th>
              </tr>
            </thead>
            <tbody>
              {crises.map((c) => {
                const probColor =
                  c.predicted_probability >= 0.7
                    ? "text-red-400"
                    : c.predicted_probability >= 0.4
                      ? "text-yellow-400"
                      : "text-green-400";
                return (
                  <tr
                    key={c.episode_id}
                    className="border-b border-border/30"
                  >
                    <td className="py-1.5 pr-3 font-medium">{c.name}</td>
                    <td className={`py-1.5 pr-3 text-right font-mono ${probColor}`}>
                      {(c.predicted_probability * 100).toFixed(1)}%
                    </td>
                    <td className="py-1.5 pr-3 text-center">
                      {c.actual_crisis ? (
                        <Badge variant="destructive">Crisis</Badge>
                      ) : (
                        <Badge variant="secondary">No crisis</Badge>
                      )}
                    </td>
                    <td className="py-1.5 pr-3 text-right font-mono">
                      {c.rmse.toFixed(4)}
                    </td>
                    <td className="py-1.5 pr-3 text-right font-mono">
                      {c.crps.toFixed(4)}
                    </td>
                    <td className="py-1.5 text-center">
                      <Badge
                        variant={c.pass_verdict ? "default" : "destructive"}
                      >
                        {c.pass_verdict ? "Pass" : "Fail"}
                      </Badge>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

// ── Panel 4: Channel Decomposition ───────────────────────────

function ChannelDecomposition({
  channels,
}: {
  channels: AccuracyChannelAblation[];
}) {
  const chartData = channels.map((c) => ({
    channel: c.channel,
    delta: c.delta_auroc,
    ci_lower: c.delta_ci_lower,
    ci_upper: c.delta_ci_upper,
    significant: c.significant,
    full_auroc: c.full_auroc,
    ablated_auroc: c.ablated_auroc,
  }));

  const channelExplainers: Record<string, string> = {
    Financial: "Cross-border bank mark-to-market losses (Allen & Gale 2000)",
    Trade: "Export demand spillovers between trade partners (Eichengreen et al. 1996)",
    Portfolio: "Capital flow reversals driven by risk sentiment (Rey 2015, Calvo 1998)",
    FX: "Exchange rate pass-through from capital outflows (Dornbusch)",
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Channel Ablation Study (H5)
          <span className="ml-2 text-sm font-normal text-muted-foreground">
            Remove each channel, measure AUROC drop
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart
            data={chartData}
            layout="vertical"
            margin={{ top: 5, right: 30, bottom: 5, left: 80 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis
              type="number"
              tick={{ fill: "#a1a1aa", fontSize: 11 }}
              label={{
                value: "AUROC drop when removed",
                position: "bottom",
                fill: "#71717a",
                fontSize: 11,
              }}
            />
            <YAxis
              dataKey="channel"
              type="category"
              tick={{ fill: "#a1a1aa", fontSize: 12 }}
              width={80}
            />
            <Tooltip
              contentStyle={{
                background: "#18181b",
                border: "1px solid #3f3f46",
                borderRadius: 6,
              }}
              formatter={(value, _name, entry) => {
                const v = Number(value);
                const p = entry.payload as Record<string, number | string>;
                return [
                  `AUROC drop: ${v.toFixed(4)} [${Number(p.ci_lower).toFixed(4)}, ${Number(p.ci_upper).toFixed(4)}]`,
                  (channelExplainers[String(p.channel)] || p.channel) as string,
                ];
              }}
            />
            <Bar
              dataKey="delta"
              fill="#f59e0b"
              radius={[0, 4, 4, 0]}
              label={{
                position: "right",
                fill: "#a1a1aa",
                fontSize: 10,
                formatter: (v) => Number(v).toFixed(3),
              }}
            />
          </BarChart>
        </ResponsiveContainer>
        <div className="mt-3 space-y-1">
          {channels.map((c) => (
            <div key={c.channel} className="flex items-center gap-2 text-xs">
              <span className="w-20 font-medium">{c.channel}</span>
              <span className="text-muted-foreground">
                {channelExplainers[c.channel]}
              </span>
              <span className="ml-auto">
                {c.significant ? (
                  <Badge variant="default">Significant</Badge>
                ) : (
                  <Badge variant="secondary">Not significant</Badge>
                )}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          A channel is significant if its 95% CI excludes zero. Significant
          channels demonstrate that the contagion mechanism adds genuine
          predictive power.
        </p>
      </CardContent>
    </Card>
  );
}

// ── Panel 5: Model Evolution ─────────────────────────────────

function ModelEvolution({
  data,
}: {
  data: AccuracyModelEvolutionResponse;
}) {
  const chartData = data.snapshots.map((s) => ({
    sprint: `S${s.sprint}`,
    auroc_4q: s.auroc_4q,
    auroc_8q: s.auroc_8q,
    description: s.description,
    date: s.date,
  }));

  const trendColor =
    data.trend === "improving"
      ? "text-green-400"
      : data.trend === "declining"
        ? "text-red-400"
        : "text-yellow-400";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          Model Evolution
          <span className={`text-sm font-normal ${trendColor}`}>
            ({data.trend})
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart
            data={chartData}
            margin={{ top: 5, right: 20, bottom: 5, left: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis
              dataKey="sprint"
              tick={{ fill: "#a1a1aa", fontSize: 11 }}
            />
            <YAxis
              domain={[0.5, 1.0]}
              tick={{ fill: "#a1a1aa", fontSize: 11 }}
            />
            <Tooltip
              contentStyle={{
                background: "#18181b",
                border: "1px solid #3f3f46",
                borderRadius: 6,
              }}
              formatter={(value, name) => [
                Number(value).toFixed(3),
                name === "auroc_4q" ? "4Q AUROC" : "8Q AUROC",
              ]}
              labelFormatter={(_label, payload) => {
                const items = payload as unknown as Array<{ payload?: Record<string, string> }>;
                const item = items?.[0]?.payload;
                return item
                  ? `${item.sprint}: ${item.description} (${item.date})`
                  : String(_label);
              }}
            />
            <Legend />
            <ReferenceLine
              y={0.85}
              stroke="#6b7280"
              strokeDasharray="5 5"
              label={{ value: "BIS benchmark", fill: "#6b7280", fontSize: 10 }}
            />
            <Line
              type="monotone"
              dataKey="auroc_4q"
              name="4Q AUROC"
              stroke="#3b82f6"
              strokeWidth={2}
              dot={{ r: 4 }}
            />
            <Line
              type="monotone"
              dataKey="auroc_8q"
              name="8Q AUROC"
              stroke="#6366f1"
              strokeWidth={2}
              dot={{ r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
        <p className="mt-2 text-xs text-muted-foreground">
          Tracks how GUHMM's crisis prediction accuracy has changed across
          sprints. Trend is {data.trend} — answering "Is the model getting
          better over time?"
        </p>
      </CardContent>
    </Card>
  );
}

// ── Panel 6: Contagion Diagnostics ───────────────────────────

function ContagionDiagnostics({
  data,
}: {
  data: AccuracyContagionDiagnosticsResponse;
}) {
  const pc1Color =
    data.global_cycle_pc1_pct >= 25
      ? "text-green-400"
      : data.global_cycle_pc1_pct >= 20
        ? "text-yellow-400"
        : "text-red-400";

  const embiColor =
    Math.abs(data.hierarchy_tax_embi_r) >= 0.6
      ? "text-green-400"
      : Math.abs(data.hierarchy_tax_embi_r) >= 0.4
        ? "text-yellow-400"
        : "text-red-400";

  return (
    <Card>
      <CardHeader>
        <CardTitle>Contagion Diagnostics</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          {/* Forbes-Rigobon */}
          <div>
            <h3 className="mb-2 text-sm font-medium">
              Forbes-Rigobon Test
              <Tip term="Forbes-Rigobon" />
            </h3>
            <div className="space-y-1.5">
              {data.forbes_rigobon.map((fr) => (
                <div
                  key={fr.crisis_pair}
                  className="flex items-center justify-between text-xs"
                >
                  <span className="truncate pr-2">{fr.crisis_pair}</span>
                  <span>
                    {fr.is_contagion ? (
                      <Badge variant="default">Contagion</Badge>
                    ) : (
                      <Badge variant="secondary">Interdependence</Badge>
                    )}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              {data.forbes_rigobon.filter((fr) => fr.is_contagion).length}/
              {data.forbes_rigobon.length} pairs show true contagion after
              adjusting for heteroscedasticity.
            </p>
          </div>

          {/* Global Cycle PC1 */}
          <div>
            <h3 className="mb-2 text-sm font-medium">
              Global Financial Cycle (H6)
              <Tip term="Global cycle PC1" />
            </h3>
            <div className={`text-3xl font-bold ${pc1Color}`}>
              {data.global_cycle_pc1_pct.toFixed(1)}%
            </div>
            <div className="text-sm text-muted-foreground">
              PC1 variance explained
            </div>
            <div className="mt-2 text-xs text-muted-foreground">
              {data.global_cycle_pc1_pct >= 25 ? (
                <span className="text-green-400">
                  H6 confirmed: single global cycle emerges (Rey 2015)
                </span>
              ) : (
                <span className="text-yellow-400">
                  Below 25% threshold — weak global cycle signal
                </span>
              )}
            </div>
          </div>

          {/* Hierarchy Tax vs EMBI+ */}
          <div>
            <h3 className="mb-2 text-sm font-medium">
              Hierarchy Tax (H7)
              <Tip term="Hierarchy tax" />
            </h3>
            <div className={`text-3xl font-bold ${embiColor}`}>
              r = {data.hierarchy_tax_embi_r.toFixed(3)}
            </div>
            <div className="text-sm text-muted-foreground">
              Correlation with EMBI+ spreads
            </div>
            <div className="mt-1 text-xs text-muted-foreground">
              p = {data.hierarchy_tax_embi_p.toFixed(4)}
            </div>
            <div className="mt-2 text-xs text-muted-foreground">
              {Math.abs(data.hierarchy_tax_embi_r) >= 0.6 ? (
                <span className="text-green-400">
                  H7 confirmed: simulated hierarchy tax predicts real-world EM
                  borrowing costs
                </span>
              ) : (
                <span className="text-yellow-400">
                  Below r = 0.60 threshold — weak EMBI+ correlation
                </span>
              )}
            </div>
            {data.n_sudden_stops_simulated > 0 && (
              <div className="mt-2 text-xs">
                {data.n_sudden_stops_simulated} sudden stops simulated (Calvo
                1998)
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
