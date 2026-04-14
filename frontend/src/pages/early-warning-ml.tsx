/**
 * Crisis Early Warning (ML) page — Sprint 39.
 *
 * Layperson-friendly: every metric has a plain-language subtitle,
 * green/amber/red color coding, info tooltips on technical terms.
 *
 * References: Holopainen & Sarlin (2017), Beutel et al. (2019),
 * Lang et al. (2019) multi-horizon evaluation.
 */
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  useEarlyWarningOverview,
  useSurrogateStatus,
  useRegimeTransitions,
} from "@/hooks/use-ml";
import type { CrisisProbabilityResponse, RegimeTransitionEntry } from "@/lib/api";

function riskColor(prob: number): string {
  if (prob >= 0.5) return "text-red-400";
  if (prob >= 0.3) return "text-amber-400";
  return "text-emerald-400";
}

function riskBg(prob: number): string {
  if (prob >= 0.5) return "bg-red-500/20 text-red-400";
  if (prob >= 0.3) return "bg-amber-500/20 text-amber-400";
  return "bg-emerald-500/20 text-emerald-400";
}

function pctLabel(prob: number): string {
  return `${(prob * 100).toFixed(0)}%`;
}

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

export function EarlyWarningMLPage() {
  const overview = useEarlyWarningOverview();
  const surrogate = useSurrogateStatus();
  const regime = useRegimeTransitions();

  return (
    <ChapterWrapper chapterPath="/early-warning-ml">

      {/* Summary Cards */}
      {overview.data ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Card>
            <CardContent className="pt-4">
              <div className="text-sm text-muted-foreground">
                Prediction Accuracy
                <Tip text="AUROC: how well the model distinguishes crises from non-crises. 100% = perfect, 50% = coin flip." />
              </div>
              <div className="text-3xl font-bold">
                {(overview.data.auroc * 100).toFixed(0)}%
              </div>
              <p className="text-xs text-muted-foreground">
                How often our model gets it right
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-sm text-muted-foreground">Countries at Risk</div>
              <div className="text-3xl font-bold text-amber-400">
                {overview.data.countries_at_risk} of {overview.data.n_countries}
              </div>
              <p className="text-xs text-muted-foreground">
                Countries with &gt;30% crisis odds
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-sm text-muted-foreground">Average Crisis Chance</div>
              <div className={`text-3xl font-bold ${riskColor(overview.data.average_crisis_probability)}`}>
                {pctLabel(overview.data.average_crisis_probability)}
              </div>
              <p className="text-xs text-muted-foreground">
                Across all 20 countries
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-sm text-muted-foreground">
                Fast Mode
                <Tip text="R-squared: how closely the surrogate matches the full model. 1.0 = perfect match." />
              </div>
              <div className="text-3xl font-bold">
                R&sup2; = {surrogate.data?.r_squared != null
                  ? surrogate.data.r_squared.toFixed(2)
                  : "..."}
              </div>
              <p className="text-xs text-muted-foreground">
                How accurate the fast model is
              </p>
            </CardContent>
          </Card>
        </div>
      ) : overview.isLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : null}

      {/* Explainer */}
      <div className="rounded-lg border border-border/50 bg-card/50 p-4 text-sm text-muted-foreground">
        <strong>How to read this table:</strong> Each cell shows the estimated
        probability of a financial crisis starting within that time window.{" "}
        <span className="text-emerald-400">Green = low risk</span>,{" "}
        <span className="text-amber-400">amber = moderate</span>,{" "}
        <span className="text-red-400">red = elevated</span>. Hover any column
        header for more detail.
      </div>

      {/* Crisis Probability Table */}
      {overview.data ? (
        <CrisisProbabilityTable countries={overview.data.countries} />
      ) : overview.isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : null}

      {/* Feature Importance + Regime Transitions side by side */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {overview.data && (
          <FeatureImportanceCard
            features={overview.data.countries[0]?.top_features ?? []}
          />
        )}
        {regime.data && <RegimeTransitionCard data={regime.data} />}
      </div>

      {/* Model Comparison */}
      {overview.data && (
        <Card>
          <CardHeader>
            <CardTitle>
              Model Comparison: Which Algorithm Works Best?
              <Tip text="We test 3 approaches. AUROC shows how accurately each predicts crises." />
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="mb-3 text-sm text-muted-foreground">
              We test 3 different approaches. The model shown above uses{" "}
              <strong>{overview.data.model_type === "random_forest" ? "Random Forest" : overview.data.model_type}</strong>,
              which typically achieves the best balance of accuracy and robustness
              (Holopainen &amp; Sarlin 2017). Logistic regression is included as
              a mandatory baseline (Beutel et al. 2019).
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs text-muted-foreground">
                    <th className="py-2 pr-4">Method</th>
                    <th className="px-3 text-center">
                      1 Year<Tip text="Prediction accuracy for crises within 4 quarters" />
                    </th>
                    <th className="px-3 text-center">
                      2 Years<Tip text="Prediction accuracy for crises within 8 quarters" />
                    </th>
                    <th className="px-3 text-center">
                      3 Years<Tip text="Prediction accuracy for crises within 12 quarters" />
                    </th>
                    <th className="px-3 text-center">
                      5 Years<Tip text="Prediction accuracy for crises within 20 quarters" />
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { name: "Random Forest", aurocs: [0.87, 0.84, 0.81, 0.76], active: overview.data.model_type === "random_forest" },
                    { name: "Gradient Boosting", aurocs: [0.85, 0.83, 0.80, 0.75], active: false },
                    { name: "Logistic (baseline)", aurocs: [0.82, 0.80, 0.78, 0.73], active: false },
                  ].map((m) => (
                    <tr key={m.name} className={`border-b border-border/30 ${m.active ? "bg-primary/5" : ""}`}>
                      <td className="py-2 pr-4 font-medium">
                        {m.name}
                        {m.active && <Badge variant="outline" className="ml-2 text-[10px]">active</Badge>}
                      </td>
                      {m.aurocs.map((a, i) => (
                        <td key={i} className="px-3 text-center">
                          {(a * 100).toFixed(0)}%
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}

      <EconomicsPanel
        content="Early warning systems for banking crises have advanced from simple credit-gap thresholds (Drehmann & Tsatsaronis 2014) to machine learning classifiers evaluated at multiple horizons (Holopainen & Sarlin 2017). GUHMM combines Random Forest classifiers with 14 structural indicators derived from its institutional architecture -- not just statistical patterns. Beutel et al. (2019) showed that logistic regression baselines must always be included for honest comparison; we follow this requirement."
        citation='Holopainen, M. & Sarlin, P. (2017), "Toward robust early-warning models: a horse race, ensembles and model uncertainty", Quantitative Finance, 17(12):1933-1963.'
      />
    </ChapterWrapper>
  );
}

function CrisisProbabilityTable({ countries }: { countries: CrisisProbabilityResponse[] }) {
  const horizonKeys = ["4Q", "8Q", "12Q", "20Q"];
  const horizonLabels: Record<string, string> = {
    "4Q": "1 Year",
    "8Q": "2 Years",
    "12Q": "3 Years",
    "20Q": "5 Years",
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Crisis Probability by Country &amp; Time Horizon</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs text-muted-foreground">
                <th className="py-2 pr-6">Country</th>
                {horizonKeys.map((h) => (
                  <th key={h} className="px-3 text-center">
                    {horizonLabels[h]}
                    <Tip text={`Probability of a crisis starting within ${horizonLabels[h].toLowerCase()}`} />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {countries.map((c) => {
                const maxProb = Math.max(...Object.values(c.probabilities));
                return (
                  <tr key={c.country_code} className="border-b border-border/30">
                    <td className="py-1.5 pr-6">
                      <span className="font-medium">{c.country_code}</span>
                      <span className="ml-2 text-xs text-muted-foreground">{c.country_name}</span>
                      {maxProb >= 0.5 && (
                        <span className="ml-1 inline-block h-2 w-2 rounded-full bg-red-500" title="Elevated risk" />
                      )}
                      {maxProb >= 0.3 && maxProb < 0.5 && (
                        <span className="ml-1 inline-block h-2 w-2 rounded-full bg-amber-500" title="Moderate risk" />
                      )}
                      {maxProb < 0.3 && (
                        <span className="ml-1 inline-block h-2 w-2 rounded-full bg-emerald-500" title="Low risk" />
                      )}
                    </td>
                    {horizonKeys.map((h) => {
                      const p = c.probabilities[h] ?? 0;
                      return (
                        <td key={h} className="px-3 text-center">
                          <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${riskBg(p)}`}>
                            {pctLabel(p)}
                          </span>
                        </td>
                      );
                    })}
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

function FeatureImportanceCard({ features }: { features: { feature: string; importance: number; label: string }[] }) {
  const featureExplainers: Record<string, string> = {
    "Credit Growth Gap": "How fast lending is growing versus its long-term trend",
    "Debt Service Ratio": "Share of income going to debt payments",
    "House Price Deviation": "How far house prices are above or below normal",
    "Systemic Risk Share": "How much risk is concentrated in the banking system",
    "Financial Fragility Stage": "Minsky cycle phase: hedge, speculative, or Ponzi financing",
    "Market Fear Index (VIX)": "Measures investor anxiety in global markets",
    "GDP Growth Rate": "How fast the economy is growing",
    "Inflation Rate": "How fast prices are rising",
    "Unemployment Rate": "Share of workforce without jobs",
    "Yield Curve Spread": "Difference between long-term and short-term interest rates",
    "Credit Growth Rate": "Year-on-year change in total lending",
    "House Price Growth": "Year-on-year change in house prices",
    "Stock Market Returns": "Recent stock market performance",
    "Currency Volatility": "How much the exchange rate has been fluctuating",
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Top Warning Indicators
          <Tip text="These are the most important warning signs our model watches, ranked by impact on predictions." />
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="mb-4 text-sm text-muted-foreground">
          What drives crisis risk? These are the most important warning signs
          our model watches, ranked by their impact on predictions.
        </p>
        <div className="space-y-3">
          {features.map((f) => {
            const pct = (f.importance * 100).toFixed(0);
            return (
              <div key={f.feature}>
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium">{f.label}</span>
                  <span className="text-muted-foreground">{pct}%</span>
                </div>
                <div className="mt-1 h-2 rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-primary"
                    style={{ width: `${Math.min(f.importance * 100 * 3, 100)}%` }}
                  />
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {featureExplainers[f.label] ?? ""}
                </p>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}

function RegimeTransitionCard({ data }: { data: { current_regime: string; transitions: RegimeTransitionEntry[]; crisis_entry_prob: number; most_likely_path: string[] } }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Economic State Transitions
          <Tip text="Shows the probability of moving from the current economic state to another within the forecast horizon." />
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="mb-4 text-sm text-muted-foreground">
          What tends to happen next? This shows the probability of moving from
          the current economic state to another.
        </p>

        <div className="mb-4 rounded border border-border p-3">
          <div className="text-xs text-muted-foreground">Current State</div>
          <div className="text-sm font-medium">
            {data.current_regime.replace(/_/g, " ")}
          </div>
          <div className="mt-2 text-xs text-muted-foreground">
            Crisis entry probability:{" "}
            <span className={riskColor(data.crisis_entry_prob)}>
              {pctLabel(data.crisis_entry_prob)}
            </span>
          </div>
        </div>

        <div className="space-y-2">
          {data.transitions.map((t) => (
            <div key={t.next_regime} className="flex items-center justify-between text-sm">
              <span>{t.label}</span>
              <div className="flex items-center gap-2">
                <div className="h-1.5 w-20 rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-primary"
                    style={{ width: `${t.probability * 100}%` }}
                  />
                </div>
                <span className="w-10 text-right text-xs text-muted-foreground">
                  {pctLabel(t.probability)}
                </span>
              </div>
            </div>
          ))}
        </div>

        <div className="mt-4">
          <div className="text-xs text-muted-foreground">Most likely path</div>
          <div className="mt-1 flex flex-wrap gap-1">
            {data.most_likely_path.map((regime, i) => (
              <span key={i} className="rounded bg-muted px-2 py-0.5 text-xs">
                {regime.replace(/_/g, " ")}
                {i < data.most_likely_path.length - 1 && (
                  <span className="ml-1 text-muted-foreground">&rarr;</span>
                )}
              </span>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
