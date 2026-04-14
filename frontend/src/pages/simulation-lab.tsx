import { useState, useCallback } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { HowToRead } from "@/components/education/how-to-read";
import { Tip } from "@/components/education/tip";
import {
  useSimulationParameters,
  useScenarioPresets,
  useCounterfactual,
} from "@/hooks/use-simulation-lab";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend,
} from "recharts";
import type { CounterfactualResponse, SimulationParameter } from "@/lib/api";

const PARAM_EXPLAINERS: Record<string, string> = {
  policy_rate: "Central bank interest rate (Taylor rule). Raising it tightens credit and slows investment.",
  govt_spending_ratio: "Government spending as share of GDP. Higher spending stimulates demand but increases bonds outstanding.",
  cet1_min: "Minimum Common Equity Tier 1 ratio for banks. Higher requirements reduce lending capacity.",
  rw_corporate: "Risk weight on corporate loans. Higher weights mean banks need more capital per loan.",
  dti_max: "Maximum debt-to-income ratio for mortgages. Tighter limits reduce household borrowing.",
  alpha1: "Household propensity to consume from income (Godley-Lavoie). Higher = more spending per dollar earned.",
  alpha2: "Household propensity to consume from wealth. Higher = stronger wealth effects on consumption.",
  keen_coeff: "Sensitivity of firm investment to profit rate (Keen). Higher = more volatile boom-bust cycles.",
  enable_reflexivity: "Turns on Brock-Hommes (1998) adaptive belief system. Fundamentalist/chartist switching amplifies or dampens market sentiment.",
  reflexivity_beta: "Intensity of choice in Brock-Hommes switching. Higher beta = faster herding, more volatile sentiment.",
};

function ParameterSlider({
  param,
  value,
  onChange,
}: {
  param: SimulationParameter;
  value: number;
  onChange: (v: number) => void;
}) {
  const explainer = PARAM_EXPLAINERS[param.name];
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <label className="text-sm font-medium">
          {param.label}
          {explainer && <Tip text={explainer} />}
        </label>
        <span className="text-xs font-mono text-muted-foreground">
          {value} {param.unit}
        </span>
      </div>
      <input
        type="range"
        min={param.min_value}
        max={param.max_value}
        step={param.step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-primary"
      />
      <p className="text-xs text-muted-foreground">{param.description}</p>
    </div>
  );
}

export function SimulationLabPage() {
  const params = useSimulationParameters();
  const presets = useScenarioPresets();
  const counterfactual = useCounterfactual();

  const [selectedPreset, setSelectedPreset] = useState("baseline");
  const [overrides, setOverrides] = useState<Record<string, number>>({});
  const [result, setResult] = useState<CounterfactualResponse | null>(null);

  const handlePresetChange = useCallback(
    (presetName: string) => {
      setSelectedPreset(presetName);
      if (presets.data && presets.data[presetName]) {
        setOverrides({ ...presets.data[presetName] });
      } else {
        setOverrides({});
      }
      setResult(null);
    },
    [presets.data],
  );

  const handleSliderChange = useCallback((name: string, value: number) => {
    setOverrides((prev) => ({ ...prev, [name]: value }));
    setResult(null);
  }, []);

  const handleRun = useCallback(() => {
    counterfactual.mutate(
      { base_scenario: selectedPreset, parameter_overrides: overrides },
      { onSuccess: (data) => setResult(data) },
    );
  }, [counterfactual, selectedPreset, overrides]);

  const getSliderValue = (p: SimulationParameter): number => {
    return overrides[p.name] ?? p.default;
  };

  const comparisonData = result
    ? Object.keys(result.baseline_summary).map((key) => ({
        metric: key.replace(/_/g, " "),
        baseline: result.baseline_summary[key],
        counterfactual: result.counterfactual_summary[key],
      }))
    : [];

  return (
    <ChapterWrapper chapterPath="/simulation">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left: Controls */}
        <div className="space-y-4 lg:col-span-1">
          {/* Preset selector */}
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">
                Scenario Preset
                <Tip text="Pre-configured parameter sets for common counterfactual experiments. 'baseline' uses default values; other presets adjust parameters to simulate specific policy changes." />
              </CardTitle>
            </CardHeader>
            <CardContent>
              {presets.isLoading ? (
                <Skeleton className="h-10 w-full" />
              ) : presets.data ? (
                <Select
                  value={selectedPreset}
                  onChange={(e) => handlePresetChange(e.target.value)}
                  className="w-full"
                >
                  {Object.keys(presets.data).map((name) => (
                    <option key={name} value={name}>
                      {name.replace(/_/g, " ")}
                    </option>
                  ))}
                </Select>
              ) : null}
            </CardContent>
          </Card>

          {/* Parameter sliders */}
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Parameters</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {params.isLoading ? (
                <Skeleton className="h-48 w-full" />
              ) : params.data ? (
                params.data.map((p, i) => {
                  const isFirstReflexivity =
                    p.name === "enable_reflexivity" &&
                    (i === 0 || params.data![i - 1].name !== "enable_reflexivity");
                  return (
                    <div key={p.name}>
                      {isFirstReflexivity && (
                        <div className="mb-2 mt-4 border-t pt-3">
                          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                            Reflexivity (Soros 1987 / Brock-Hommes 1998)
                          </p>
                          <p className="mt-1 text-xs text-muted-foreground">
                            Market sentiment feedback loop. When enabled, chartist/fundamentalist
                            switching amplifies boom-bust dynamics.
                          </p>
                        </div>
                      )}
                      <ParameterSlider
                        param={p}
                        value={getSliderValue(p)}
                        onChange={(v) => handleSliderChange(p.name, v)}
                      />
                    </div>
                  );
                })
              ) : null}
            </CardContent>
          </Card>

          {/* Run button */}
          <button
            onClick={handleRun}
            disabled={counterfactual.isPending}
            className="w-full rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
          >
            {counterfactual.isPending ? "Running..." : "Run Counterfactual"}
          </button>

          {counterfactual.isError && (
            <p className="text-sm text-destructive">
              Error: {(counterfactual.error as Error).message}
            </p>
          )}
        </div>

        {/* Right: Results */}
        <div className="space-y-4 lg:col-span-2">
          {!result && !counterfactual.isPending && (
            <Card>
              <CardContent className="py-12 text-center">
                <p className="text-muted-foreground">
                  Adjust parameters and run a counterfactual to see results.
                </p>
                <p className="mt-2 text-xs text-muted-foreground">
                  Try the "remove_sovereign_privilege" preset to see what happens
                  when Basel III's 0% risk weight for government bonds is removed.
                </p>
              </CardContent>
            </Card>
          )}

          {counterfactual.isPending && (
            <Card>
              <CardContent className="py-12">
                <Skeleton className="mx-auto h-48 w-full" />
              </CardContent>
            </Card>
          )}

          {result && (
            <>
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">
                    Counterfactual Result
                    <Badge variant="secondary" className="ml-2">
                      {result.base_scenario.replace(/_/g, " ")}
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="mb-2 text-xs text-muted-foreground">
                    Modified:{" "}
                    {Object.entries(result.modified_parameters)
                      .map(([k, v]) => `${k}=${v}`)
                      .join(", ")}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Baseline vs Counterfactual</CardTitle>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={350}>
                    <BarChart data={comparisonData}>
                      <XAxis dataKey="metric" stroke="#a1a1aa" fontSize={11} angle={-25} textAnchor="end" height={70} />
                      <YAxis stroke="#a1a1aa" fontSize={11} />
                      <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #27272a" }} />
                      <Legend />
                      <Bar dataKey="baseline" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="counterfactual" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                  <HowToRead
                    items={[
                      "Blue bars show baseline values; amber bars show the counterfactual outcome.",
                      "Positive delta means the counterfactual increased the metric; negative means it decreased.",
                      "Look for nonlinear effects: removing all sovereign privileges simultaneously may produce a larger impact than the sum of individual removals.",
                    ]}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Impact Delta</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    {Object.entries(result.delta).map(([key, val]) => (
                      <div key={key} className="rounded border p-3 text-center">
                        <p className="text-xs text-muted-foreground">{key.replace(/_/g, " ")}</p>
                        <p className={`text-lg font-bold font-mono ${val > 0 ? "text-green-400" : val < 0 ? "text-red-400" : "text-muted-foreground"}`}>
                          {typeof val === "number" && isFinite(val)
                            ? (val > 0 ? "+" : "") + val.toFixed(4)
                            : "---"}
                        </p>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>

      <EconomicsPanel
        content="The simulation follows Godley and Lavoie's (2007) stock-flow consistent methodology: every financial asset is someone's liability, enforced by double-entry bookkeeping at every time step. Agents follow post-Keynesian behavioural rules -- bounded rationality, fundamental uncertainty, and convention-based expectations (not rational expectations). The Keen (1995) nonlinear investment function generates endogenous boom-bust dynamics; the Brock-Hommes (1998) adaptive belief system adds reflexive market sentiment."
        citation="Godley, W. & Lavoie, M. (2007), Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth, Palgrave Macmillan."
        equation="C = alpha1 * YD + alpha2 * NW (consumption from income + wealth)"
      />
    </ChapterWrapper>
  );
}
