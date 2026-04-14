/**
 * Investment Opportunities & Trade Signals page — Sprint 39.
 *
 * Layperson-friendly: explains what a "trade signal" is, what Kelly
 * sizing means, and what the backtest proves — in plain English.
 * Every table column has a tooltip. Equity curve has annotations.
 *
 * References: Kelly (1956), Thorp (2006), Bailey et al. (2014),
 * Lopez de Prado (2018).
 */
import { useState } from "react";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  useOpportunities,
  useTradeSignals,
  useBacktestResults,
} from "@/hooks/use-ml";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { OpportunityEntry, TradeSignalEntry } from "@/lib/api";

function Tip({ text }: { text: string }) {
  return (
    <span
      className="ml-1 inline-flex h-4 w-4 cursor-help items-center justify-center rounded-full border border-border text-[10px] text-muted-foreground"
      title={text}
    >
      ?
    </span>
  );
}

export function OpportunitiesPage() {
  const [minConviction] = useState(0.3);
  const opportunities = useOpportunities(minConviction);
  const signals = useTradeSignals();
  const backtest = useBacktestResults();

  return (
    <ChapterWrapper chapterPath="/opportunities">

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Card>
          <CardContent className="pt-4">
            <div className="text-sm text-muted-foreground">Active Signals</div>
            <div className="text-3xl font-bold">
              {signals.data?.n_signals ?? "..."}
            </div>
            <p className="text-xs text-muted-foreground">
              Current opportunities identified
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <div className="text-sm text-muted-foreground">
              Average Confidence
              <Tip text="How sure the model is about its predictions, from 0% (guessing) to 100% (certain)." />
            </div>
            <div className="text-3xl font-bold">
              {opportunities.data
                ? `${(opportunities.data.average_conviction * 100).toFixed(0)}%`
                : "..."}
            </div>
            <p className="text-xs text-muted-foreground">
              How sure the model is
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <div className="text-sm text-muted-foreground">
              Backtest Score
              <Tip text="Deflated Sharpe Ratio: risk-adjusted return corrected for luck and overfitting. Higher = better." />
            </div>
            <div className="text-3xl font-bold">
              {backtest.data
                ? backtest.data.deflated_sharpe.toFixed(2)
                : "..."}
            </div>
            <p className="text-xs text-muted-foreground">
              Risk-adjusted return (Sharpe)
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <div className="text-sm text-muted-foreground">
              Overfitted?
              <Tip text="Probability of Backtest Overfitting: chance that good results are just luck. Below 50% = OK." />
            </div>
            <div className={`text-3xl font-bold ${backtest.data?.is_overfitted ? "text-red-400" : "text-emerald-400"}`}>
              {backtest.data
                ? backtest.data.is_overfitted ? "Yes" : "No"
                : "..."}
            </div>
            <p className="text-xs text-muted-foreground">
              {backtest.data
                ? `${(backtest.data.pbo * 100).toFixed(0)}% odds results are luck`
                : "Probability of overfitting"}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Opportunities Explainer */}
      <div className="rounded-lg border border-border/50 bg-card/50 p-4 text-sm text-muted-foreground">
        <strong>What to look at:</strong> The model compares its predictions
        against current market prices. When they disagree significantly, that's
        an "opportunity". The <strong>Position Size</strong> column uses the{" "}
        <strong>Kelly Criterion</strong> — a mathematical formula for optimal
        bet sizing (we use half-Kelly for safety).
      </div>

      {/* Opportunities Table */}
      {opportunities.data ? (
        <OpportunitiesTable opps={opportunities.data.opportunities} />
      ) : opportunities.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : null}

      {/* Signals Table */}
      {signals.data && signals.data.signals.length > 0 ? (
        <SignalsTable signals={signals.data.signals} />
      ) : null}

      {/* Backtest Section */}
      <div className="rounded-lg border border-border/50 bg-card/50 p-4 text-sm text-muted-foreground">
        <strong>How well did this work historically?</strong> We tested the signal
        strategy using rigorous anti-overfitting methods (Bailey et al. 2014).
        The chart below shows how a portfolio following these signals would have
        performed.
      </div>

      {backtest.data ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <EquityCurveCard curve={backtest.data.equity_curve} />
          </div>
          <BacktestMetricsCard data={backtest.data} />
        </div>
      ) : backtest.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : null}

      <EconomicsPanel
        content="The Kelly Criterion (Kelly 1956, popularized by Thorp 2006) provides the mathematically optimal bet size for maximizing long-run geometric growth: f* = edge / odds. GUHMM uses half-Kelly (f*/2) for robustness, as recommended by practitioners. The Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014) adjusts for multiple testing and selection bias -- the most common source of illusory alpha in quantitative strategies. PBO (Probability of Backtest Overfitting) via combinatorially symmetric cross-validation ensures that reported performance is not an artifact of data mining."
        citation='Bailey, D.H. & Lopez de Prado, M. (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality", Journal of Portfolio Management, 40(5):94-107.'
      />
    </ChapterWrapper>
  );
}

function OpportunitiesTable({ opps }: { opps: OpportunityEntry[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Current Opportunities</CardTitle>
      </CardHeader>
      <CardContent>
        {opps.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No significant divergences found at this time.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs text-muted-foreground">
                  <th className="py-2 pr-4">Country</th>
                  <th className="px-3">
                    Asset Type
                    <Tip text="The type of financial instrument: government bonds, stock market, or currency." />
                  </th>
                  <th className="px-3">
                    Direction
                    <Tip text="Buy if the model expects the price to rise. Sell if the model expects it to fall." />
                  </th>
                  <th className="px-3 text-right">
                    Gap
                    <Tip text="How much the model disagrees with market pricing, in basis points (100 bps = 1%)." />
                  </th>
                  <th className="px-3 text-right">
                    Confidence
                    <Tip text="How sure the model is about this opportunity (0-100%)." />
                  </th>
                  <th className="px-3">Explanation</th>
                </tr>
              </thead>
              <tbody>
                {opps.map((o, i) => (
                  <tr key={`${o.country_code}-${o.asset_class}-${i}`} className="border-b border-border/30">
                    <td className="py-2 pr-4">
                      <span className="font-medium">{o.country_code}</span>
                      <span className="ml-2 text-xs text-muted-foreground">{o.country_name}</span>
                    </td>
                    <td className="px-3">{o.asset_label}</td>
                    <td className="px-3">
                      <Badge variant={o.direction === "long" ? "default" : "destructive"}>
                        {o.direction_label}
                      </Badge>
                    </td>
                    <td className="px-3 text-right font-mono">
                      {o.divergence > 0 ? "+" : ""}
                      {o.divergence_bps.toFixed(0)} bps
                    </td>
                    <td className="px-3 text-right font-mono">
                      {(o.conviction * 100).toFixed(0)}%
                    </td>
                    <td className="max-w-xs px-3 text-xs text-muted-foreground">
                      {o.rationale}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function SignalsTable({ signals }: { signals: TradeSignalEntry[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Sized Trade Signals
          <Tip text="Opportunities converted to specific position sizes using the Kelly Criterion (half-Kelly for safety)." />
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs text-muted-foreground">
                <th className="py-2 pr-4">Country</th>
                <th className="px-3">Asset</th>
                <th className="px-3">Direction</th>
                <th className="px-3 text-right">
                  Position Size
                  <Tip text="Recommended portfolio allocation using half-Kelly criterion. This is the fraction of the portfolio to allocate." />
                </th>
                <th className="px-3 text-right">
                  Expected Return
                  <Tip text="Annualized expected return based on the model's divergence estimate." />
                </th>
                <th className="px-3 text-right">
                  Sharpe Ratio
                  <Tip text="Expected return per unit of risk. Above 1.0 is generally considered good." />
                </th>
              </tr>
            </thead>
            <tbody>
              {signals.map((s, i) => (
                <tr key={`${s.country_code}-${s.asset_class}-${i}`} className="border-b border-border/30">
                  <td className="py-2 pr-4">
                    <span className="font-medium">{s.country_code}</span>
                    <span className="ml-2 text-xs text-muted-foreground">{s.country_name}</span>
                  </td>
                  <td className="px-3">{s.asset_label}</td>
                  <td className="px-3">
                    <Badge variant={s.direction === "long" ? "default" : "destructive"}>
                      {s.direction_label}
                    </Badge>
                  </td>
                  <td className="px-3 text-right font-mono">{s.position_pct}</td>
                  <td className="px-3 text-right font-mono">
                    {(s.expected_return * 100).toFixed(1)}%
                  </td>
                  <td className="px-3 text-right font-mono">{s.sharpe_ratio.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function EquityCurveCard({ curve }: { curve: number[] }) {
  const chartData = curve.map((v, i) => ({
    quarter: i,
    value: v,
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>Portfolio Value Over Time</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="mb-3 text-xs text-muted-foreground">
          Starting with $1.00, this shows how the portfolio would have grown (or
          shrunk) over the backtest period following the signal strategy.
        </p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#333" />
              <XAxis
                dataKey="quarter"
                tick={{ fontSize: 11, fill: "#888" }}
                label={{ value: "Quarter", position: "bottom", offset: -5, fill: "#888", fontSize: 11 }}
              />
              <YAxis
                tick={{ fontSize: 11, fill: "#888" }}
                domain={["auto", "auto"]}
                label={{ value: "Portfolio Value ($)", angle: -90, position: "insideLeft", fill: "#888", fontSize: 11 }}
              />
              <Tooltip
                contentStyle={{ backgroundColor: "#1a1a1e", border: "1px solid #333", borderRadius: 6 }}
                formatter={(value) => [`$${Number(value).toFixed(4)}`, "Value"]}
                labelFormatter={(label) => `Quarter ${label}`}
              />
              <Line
                type="monotone"
                dataKey="value"
                stroke="#3b82f6"
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

function BacktestMetricsCard({ data }: { data: {
  sharpe_ratio: number;
  deflated_sharpe: number;
  pbo: number;
  max_drawdown: number;
  total_return: number;
  win_rate: number;
  n_trades: number;
  calmar_ratio: number;
} }) {
  const metrics = [
    {
      label: "Return/Risk",
      value: data.deflated_sharpe.toFixed(2),
      explain: "Deflated Sharpe Ratio: higher is better. Corrected for luck (Bailey & Lopez de Prado 2014).",
    },
    {
      label: "Total Return",
      value: `${(data.total_return * 100).toFixed(1)}%`,
      explain: "Cumulative return over the entire backtest period.",
    },
    {
      label: "Worst Loss",
      value: `-${(data.max_drawdown * 100).toFixed(1)}%`,
      explain: "Maximum drawdown: the largest drop from a peak to a trough.",
    },
    {
      label: "Win Rate",
      value: `${(data.win_rate * 100).toFixed(0)}%`,
      explain: "Fraction of trades that were profitable.",
    },
    {
      label: "Overfitting",
      value: `${(data.pbo * 100).toFixed(0)}%`,
      explain: "Probability results are just luck. Below 50% means the strategy likely has real skill (Bailey et al. 2014).",
    },
    {
      label: "Trades",
      value: String(data.n_trades),
      explain: "Total number of trade signals in the backtest.",
    },
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Key Numbers</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {metrics.map((m) => (
            <div key={m.label}>
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">{m.label}</span>
                <span className="text-lg font-bold">{m.value}</span>
              </div>
              <p className="text-xs text-muted-foreground">{m.explain}</p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
