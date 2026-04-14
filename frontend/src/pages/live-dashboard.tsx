/**
 * Live Monitoring Dashboard — Sprint 38.
 *
 * Summary cards (red/amber/green), traffic light grid (20 countries x 6
 * indicators), alert feed, ingestion status panel.
 *
 * References: Lang et al. (2019) d-SRI, IMF/FSB/BIS (2016) traffic lights.
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import {
  useMonitoringState,
  useTrafficLightGrid,
  useAlerts,
  useIngestionStatus,
  useTriggerIngestion,
} from "@/hooks/use-monitoring";
import type { TrafficLightGridEntry, AlertResponse } from "@/lib/api";

const LIGHT_COLORS: Record<string, string> = {
  red: "bg-red-500",
  amber: "bg-amber-500",
  green: "bg-emerald-500",
  "": "bg-zinc-700",
};

function lightDot(color: string) {
  return (
    <span
      className={`inline-block h-3 w-3 rounded-full ${LIGHT_COLORS[color] ?? "bg-zinc-700"}`}
      title={color || "n/a"}
    />
  );
}

export function LiveDashboardPage() {
  const state = useMonitoringState();
  const grid = useTrafficLightGrid();
  const alerts = useAlerts({ limit: 20 });
  const ingestion = useIngestionStatus();
  const triggerMutation = useTriggerIngestion();
  const [alertFilter, setAlertFilter] = useState<string>("");

  return (
    <ChapterWrapper chapterPath="/monitoring">

      {/* Summary Cards */}
      {state.data ? (
        <SummaryCards
          total={state.data.total_countries}
          red={state.data.countries_red}
          amber={state.data.countries_amber}
          green={state.data.countries_green}
          lastUpdate={state.data.last_update}
          alertCount={alerts.data?.total ?? 0}
        />
      ) : state.isLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : null}

      {/* Traffic Light Grid */}
      {grid.data ? (
        <TrafficLightGrid entries={grid.data.countries} />
      ) : grid.isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : null}

      {/* Alert Feed + Ingestion Status side by side */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle>Recent Alerts</CardTitle>
              <select
                value={alertFilter}
                onChange={(e) => setAlertFilter(e.target.value)}
                className="rounded border border-border bg-background px-2 py-1 text-xs"
              >
                <option value="">All levels</option>
                <option value="critical">Critical</option>
                <option value="warning">Warning</option>
                <option value="info">Info</option>
              </select>
            </CardHeader>
            <CardContent>
              {alerts.isLoading ? (
                <Skeleton className="h-40 w-full" />
              ) : alerts.data?.alerts.length === 0 ? (
                <p className="text-sm text-muted-foreground">No alerts</p>
              ) : (
                <AlertFeed
                  alerts={
                    alertFilter
                      ? alerts.data!.alerts.filter((a) => a.level === alertFilter)
                      : alerts.data!.alerts
                  }
                />
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle>Ingestion Status</CardTitle>
            <button
              onClick={() => triggerMutation.mutate(undefined)}
              disabled={triggerMutation.isPending}
              className="rounded bg-primary px-3 py-1 text-xs text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
            >
              {triggerMutation.isPending ? "Fetching..." : "Refresh All"}
            </button>
          </CardHeader>
          <CardContent>
            {ingestion.isLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : ingestion.data ? (
              <IngestionPanel data={ingestion.data} />
            ) : null}
            {triggerMutation.isSuccess && (
              <p className="mt-2 text-xs text-green-400">
                Fetched {triggerMutation.data.sources_fetched} sources
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <EconomicsPanel
        content="The BIS credit-to-GDP gap is the single best early warning indicator for banking crises (Drehmann & Tsatsaronis 2014), but it misses non-credit crises. GUHMM combines six indicators -- credit gap, debt service ratio, house price deviation, SRISK share, Minsky fragility stage, and VIX -- with DTW historical pattern matching against 13 pre-crisis episodes to improve both sensitivity and specificity."
        citation='Drehmann, M. & Tsatsaronis, K. (2014), "The credit-to-GDP gap and countercyclical capital buffers: questions and answers", BIS Quarterly Review, March.'
      />
    </ChapterWrapper>
  );
}

function SummaryCards({
  total,
  red,
  amber,
  green,
  lastUpdate,
  alertCount,
}: {
  total: number;
  red: number;
  amber: number;
  green: number;
  lastUpdate: string | null;
  alertCount: number;
}) {
  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
      <Card>
        <CardContent className="pt-4">
          <div className="flex items-center gap-2">
            <span className="h-3 w-3 rounded-full bg-red-500" />
            <span className="text-sm text-muted-foreground">Red</span>
          </div>
          <div className="text-3xl font-bold">{red}</div>
        </CardContent>
      </Card>
      <Card>
        <CardContent className="pt-4">
          <div className="flex items-center gap-2">
            <span className="h-3 w-3 rounded-full bg-amber-500" />
            <span className="text-sm text-muted-foreground">Amber</span>
          </div>
          <div className="text-3xl font-bold">{amber}</div>
        </CardContent>
      </Card>
      <Card>
        <CardContent className="pt-4">
          <div className="flex items-center gap-2">
            <span className="h-3 w-3 rounded-full bg-emerald-500" />
            <span className="text-sm text-muted-foreground">Green</span>
          </div>
          <div className="text-3xl font-bold">{green}</div>
        </CardContent>
      </Card>
      <Card>
        <CardContent className="pt-4">
          <div className="text-sm text-muted-foreground">
            {total} countries | {alertCount} alerts
          </div>
          <div className="mt-1 text-xs text-muted-foreground">
            Updated: {lastUpdate ? new Date(lastUpdate).toLocaleTimeString() : "never"}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

const INDICATORS = ["credit_gap", "dsr", "hpi_deviation", "srisk_share", "minsky", "vix"] as const;
const INDICATOR_LABELS: Record<string, string> = {
  credit_gap: "Credit Gap",
  dsr: "DSR",
  hpi_deviation: "HPI Dev",
  srisk_share: "SRISK",
  minsky: "Minsky",
  vix: "VIX",
};

function TrafficLightGrid({ entries }: { entries: TrafficLightGridEntry[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Traffic Light Grid (20 countries x 6 indicators)</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs text-muted-foreground">
                <th className="py-2 pr-4">Country</th>
                <th className="px-2 text-center">Composite</th>
                {INDICATORS.map((ind) => (
                  <th key={ind} className="px-2 text-center">
                    {INDICATOR_LABELS[ind]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.country_code} className="border-b border-border/30">
                  <td className="py-1.5 pr-4">
                    <Link
                      to={`/monitoring/${entry.country_code}`}
                      className="font-medium text-primary hover:underline"
                    >
                      {entry.country_code}
                    </Link>
                    <span className="ml-2 text-xs text-muted-foreground">
                      {entry.country_name}
                    </span>
                    <Badge variant="outline" className="ml-2 text-[10px]">
                      {entry.tier}
                    </Badge>
                  </td>
                  <td className="px-2 text-center">{lightDot(entry.composite)}</td>
                  {INDICATORS.map((ind) => (
                    <td key={ind} className="px-2 text-center">
                      {lightDot(entry[ind] || "")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

const LEVEL_COLORS: Record<string, "destructive" | "secondary" | "default"> = {
  critical: "destructive",
  warning: "secondary",
  info: "default",
};

function AlertFeed({ alerts }: { alerts: AlertResponse[] }) {
  return (
    <div className="space-y-2 max-h-72 overflow-y-auto">
      {alerts.map((a) => (
        <div
          key={a.alert_id}
          className="flex items-start gap-3 rounded border border-border/30 p-2 text-xs"
        >
          <Badge variant={LEVEL_COLORS[a.level] ?? "default"} className="mt-0.5 text-[10px]">
            {a.level}
          </Badge>
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <Link
                to={`/monitoring/${a.country_code}`}
                className="font-medium text-primary hover:underline"
              >
                {a.country_code}
              </Link>
              <span className="text-muted-foreground">{a.indicator}</span>
              <span className="text-muted-foreground">
                {a.previous_light} -&gt; {a.current_light}
              </span>
            </div>
            <p className="text-muted-foreground">{a.message}</p>
          </div>
          <span className="whitespace-nowrap text-muted-foreground">
            {new Date(a.timestamp).toLocaleTimeString()}
          </span>
        </div>
      ))}
    </div>
  );
}

function IngestionPanel({
  data,
}: {
  data: { running: boolean; sources: Record<string, { frequency: string; series_count: number; last_success: boolean | null }>; total_log_entries: number };
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 text-sm">
        <span className={`h-2 w-2 rounded-full ${data.running ? "bg-emerald-500" : "bg-zinc-500"}`} />
        {data.running ? "Scheduler running" : "Scheduler idle"}
      </div>
      <div className="space-y-1">
        {Object.entries(data.sources).map(([source, info]) => (
          <div
            key={source}
            className="flex items-center justify-between text-xs"
          >
            <span className="font-mono font-medium">{source}</span>
            <span className="text-muted-foreground">
              {info.frequency} | {info.series_count} series
              {info.last_success !== null && (
                <span className={info.last_success ? " text-emerald-400" : " text-red-400"}>
                  {info.last_success ? " OK" : " FAIL"}
                </span>
              )}
            </span>
          </div>
        ))}
      </div>
      <p className="text-xs text-muted-foreground">
        {data.total_log_entries} log entries
      </p>
    </div>
  );
}
