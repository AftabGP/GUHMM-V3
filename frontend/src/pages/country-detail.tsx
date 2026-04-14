/**
 * Country Detail — Sprint 38.
 *
 * Deep dive into a single country's monitoring state: composite traffic
 * light, 3 regime cards, 6 EWS indicator gauges, forward projection
 * AreaChart (p5/p50/p95 bands), top 3 historical pattern matches.
 *
 * References: Drehmann & Tsatsaronis (2014), Adrian et al. (2019) GaR.
 */
import { useParams, Link } from "react-router-dom";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { HowToRead } from "@/components/education/how-to-read";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useCountryState,
  useForwardProjection,
  usePatternMatch,
} from "@/hooks/use-monitoring";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import type { EWSIndicatorResponse, PatternMatchResponse } from "@/lib/api";

const LIGHT_BG: Record<string, string> = {
  red: "bg-red-500/20 border-red-500/50 text-red-400",
  amber: "bg-amber-500/20 border-amber-500/50 text-amber-400",
  green: "bg-emerald-500/20 border-emerald-500/50 text-emerald-400",
};

export function CountryDetailPage() {
  const { countryCode } = useParams<{ countryCode: string }>();

  // Guard before hooks — countryCode is always defined from route params
  // but hooks need a stable string to avoid conditional hook calls
  const code = countryCode ?? "";
  const enabled = code.length > 0;

  const state = useCountryState(enabled ? code : undefined);
  const forward = useForwardProjection(enabled ? code : undefined);
  const patterns = usePatternMatch(enabled ? code : undefined);

  if (!enabled) return null;

  const isLoading = state.isLoading;
  const data = state.data;

  const title = data
    ? `${data.country_name} (${data.country_code})`
    : code;
  const description = data
    ? `Tier: ${data.tier.toUpperCase()} | Updated: ${new Date(data.timestamp).toLocaleString()}`
    : undefined;

  return (
    <ChapterWrapper
      chapterPath="/monitoring"
      parentPath="/monitoring"
      fallbackTitle={title}
      whatThisShows={`Deep dive into ${code}'s current financial stability state: composite traffic light, regime classification, 6 early warning indicators, forward projection with uncertainty bands, and historical pattern matches via Dynamic Time Warping.`}
      whyItMatters="Country-level detail reveals whether stress is concentrated in credit, asset prices, or external flows -- different channels require different policy responses. The pattern matches show which historical crises most resemble current conditions."
    >
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Link to="/monitoring" className="hover:text-primary">
          Live Monitoring
        </Link>
        <span>/</span>
        <span>{code}</span>
      </div>

      {isLoading ? (
        <Skeleton className="h-10 w-64" />
      ) : data ? (
        <p className="text-sm text-muted-foreground">{description}</p>
      ) : (
        <p className="text-sm text-muted-foreground">Country not found</p>
      )}

      {data && (
        <>
          {/* Composite Traffic Light */}
          <div
            className={`inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-lg font-bold ${LIGHT_BG[data.traffic_light.composite] ?? ""}`}
          >
            <span
              className={`h-4 w-4 rounded-full ${
                data.traffic_light.composite === "red"
                  ? "bg-red-500"
                  : data.traffic_light.composite === "amber"
                    ? "bg-amber-500"
                    : "bg-emerald-500"
              }`}
            />
            Composite: {data.traffic_light.composite.toUpperCase()}
            <span className="ml-2 text-sm font-normal text-muted-foreground">
              ({data.traffic_light.n_red}R / {data.traffic_light.n_amber}A / {data.traffic_light.n_green}G)
            </span>
          </div>

          {/* Regime Cards */}
          <RegimeCards regime={data.regime} />

          {/* EWS Indicator Gauges */}
          <EWSGauges indicators={data.ews_indicators} />

          {/* Forward Projection */}
          {forward.data && Object.keys(forward.data.metrics).length > 0 ? (
            <ForwardProjectionChart data={forward.data} />
          ) : forward.isLoading ? (
            <Skeleton className="h-80 w-full" />
          ) : null}

          {/* Pattern Matches */}
          {patterns.data && patterns.data.matches.length > 0 ? (
            <PatternMatchCards matches={patterns.data.matches} />
          ) : patterns.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : null}
        </>
      )}

      <HowToRead
        items={[
          "Composite traffic light: aggregates 6 indicators into a single red/amber/green signal. Red = multiple indicators in danger zone.",
          "Regime cards: GDP growth x inflation x credit state. 'Crisis' badge means the combination historically precedes banking distress.",
          "EWS gauges: each indicator has literature-grounded thresholds (Drehmann & Tsatsaronis 2014). Green = normal, amber = elevated, red = danger.",
          "Forward projection: Monte Carlo uncertainty bands (p5/p50/p95). Wider bands = more uncertain outlook.",
          "Pattern matches: Dynamic Time Warping similarity to historical pre-crisis episodes. Higher similarity = more reason for concern.",
        ]}
      />

      <EconomicsPanel
        content="Growth-at-Risk (Adrian et al. 2019) showed that financial conditions predict the lower tail of GDP growth better than the mean. GUHMM extends this by combining 6 indicators -- credit gap, debt service ratio, house price deviation, SRISK share, Minsky stage, and VIX -- with DTW pattern matching against 13 pre-crisis episodes. The forward projection bands capture non-Gaussian downside risk that standard confidence intervals miss."
        citation='Adrian, T., Boyarchenko, N. & Giannone, D. (2019), "Vulnerable Growth", American Economic Review, 109(4):1263-1289.'
      />
    </ChapterWrapper>
  );
}

function RegimeCards({
  regime,
}: {
  regime: { gdp_regime: string; inflation_regime: string; credit_regime: string; composite_code: string; is_crisis: boolean };
}) {
  const cards = [
    { label: "GDP", value: regime.gdp_regime },
    { label: "Inflation", value: regime.inflation_regime },
    { label: "Credit", value: regime.credit_regime },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
      {cards.map((c) => (
        <Card key={c.label}>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-muted-foreground">
              {c.label} Regime
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-lg font-bold capitalize">
              {c.value.replace(/_/g, " ") || "—"}
            </div>
          </CardContent>
        </Card>
      ))}
      <Card>
        <CardHeader className="pb-1">
          <CardTitle className="text-xs text-muted-foreground">
            Composite
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-lg font-bold font-mono">
            {regime.composite_code || "—"}
          </div>
          {regime.is_crisis && (
            <Badge variant="destructive" className="mt-1 text-[10px]">
              CRISIS
            </Badge>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

const EWS_CONFIG: {
  key: keyof EWSIndicatorResponse;
  label: string;
  unit: string;
  thresholds: [number, number]; // [amber, red]
  format: (v: number | string) => string;
}[] = [
  { key: "credit_gap", label: "Credit Gap", unit: "pp", thresholds: [2, 10], format: (v) => `${Number(v).toFixed(1)}pp` },
  { key: "dsr", label: "Debt Service Ratio", unit: "%", thresholds: [20, 25], format: (v) => `${Number(v).toFixed(1)}%` },
  { key: "hpi_deviation", label: "HPI Deviation", unit: "%", thresholds: [5, 20], format: (v) => `${Number(v).toFixed(1)}%` },
  { key: "srisk_share", label: "SRISK/GDP", unit: "%", thresholds: [5, 15], format: (v) => `${Number(v).toFixed(1)}%` },
  { key: "vix", label: "VIX", unit: "", thresholds: [20, 30], format: (v) => `${Number(v).toFixed(1)}` },
  { key: "minsky_stage", label: "Minsky Stage", unit: "", thresholds: [0, 0], format: (v) => String(v) },
];

function EWSGauges({ indicators }: { indicators: EWSIndicatorResponse }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Early Warning Indicators</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
          {EWS_CONFIG.map(({ key, label, thresholds, format }) => {
            const val = indicators[key];
            const numVal = typeof val === "number" ? val : 0;
            let color = "text-emerald-400";
            if (key === "minsky_stage") {
              color =
                val === "ponzi"
                  ? "text-red-400"
                  : val === "speculative"
                    ? "text-amber-400"
                    : "text-emerald-400";
            } else if (numVal >= thresholds[1]) {
              color = "text-red-400";
            } else if (numVal >= thresholds[0]) {
              color = "text-amber-400";
            }

            return (
              <div key={key} className="text-center">
                <div className="text-xs text-muted-foreground">{label}</div>
                <div className={`text-xl font-bold ${color}`}>
                  {format(val)}
                </div>
                {key !== "minsky_stage" && (
                  <div className="mt-1 h-1.5 w-full rounded-full bg-zinc-800">
                    <div
                      className={`h-1.5 rounded-full ${
                        numVal >= thresholds[1]
                          ? "bg-red-500"
                          : numVal >= thresholds[0]
                            ? "bg-amber-500"
                            : "bg-emerald-500"
                      }`}
                      style={{
                        width: `${Math.min(100, (numVal / (thresholds[1] * 1.5)) * 100)}%`,
                      }}
                    />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}

function ForwardProjectionChart({
  data,
}: {
  data: { country_code: string; horizon_quarters: number; metrics: Record<string, { p5: number[]; p50: number[]; p95: number[] }> };
}) {
  // Pick GDP as primary metric, fall back to first available
  const metricKey = "gdp" in data.metrics ? "gdp" : Object.keys(data.metrics)[0];
  if (!metricKey) return null;
  const bands = data.metrics[metricKey];

  const chartData = bands.p50.map((_, i) => ({
    quarter: `Q${i + 1}`,
    p5: bands.p5[i],
    p50: bands.p50[i],
    p95: bands.p95[i],
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Forward Projection — {metricKey.toUpperCase()} ({data.horizon_quarters}Q)
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={300}>
          <AreaChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis dataKey="quarter" stroke="#888" fontSize={11} />
            <YAxis stroke="#888" fontSize={11} />
            <Tooltip
              contentStyle={{ backgroundColor: "#1a1a2e", border: "1px solid #333" }}
            />
            <Area
              type="monotone"
              dataKey="p95"
              stroke="none"
              fill="#3b82f6"
              fillOpacity={0.15}
              name="95th pctl"
            />
            <Area
              type="monotone"
              dataKey="p50"
              stroke="#3b82f6"
              strokeWidth={2}
              fill="#3b82f6"
              fillOpacity={0.1}
              name="Median"
            />
            <Area
              type="monotone"
              dataKey="p5"
              stroke="none"
              fill="#1a1a2e"
              fillOpacity={1}
              name="5th pctl"
            />
          </AreaChart>
        </ResponsiveContainer>
        <p className="mt-2 text-xs text-muted-foreground">
          Shaded area: 5th-95th percentile uncertainty band from Monte Carlo projections
        </p>
      </CardContent>
    </Card>
  );
}

function PatternMatchCards({ matches }: { matches: PatternMatchResponse[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Historical Pattern Matches (Top 3)</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {matches.map((m) => (
            <Card key={m.crisis_id} className="border-border/50">
              <CardContent className="p-4">
                <div className="mb-2 flex items-center justify-between">
                  <Badge variant="outline" className="text-xs">
                    #{m.rank}
                  </Badge>
                  <span className="text-xs text-muted-foreground font-mono">
                    {(m.similarity * 100).toFixed(1)}% similar
                  </span>
                </div>
                <div className="text-sm font-bold">{m.crisis_name}</div>
                <div className="text-xs text-muted-foreground font-mono">
                  {m.crisis_id}
                </div>
                <div className="mt-2 text-xs text-muted-foreground">
                  DTW distance: {m.dtw_distance.toFixed(3)}
                </div>
                {/* Similarity bar */}
                <div className="mt-2 h-1.5 w-full rounded-full bg-zinc-800">
                  <div
                    className="h-1.5 rounded-full bg-primary"
                    style={{ width: `${m.similarity * 100}%` }}
                  />
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
