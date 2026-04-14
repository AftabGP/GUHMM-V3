/**
 * Glossary page — Sprint 40.5.
 *
 * Searchable A-Z glossary of key terms used throughout the GUHMM
 * interactive evidence system. Each term links to its primary chapter.
 */
import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { Input } from "@/components/ui/input";

interface GlossaryEntry {
  term: string;
  definition: string;
  chapter?: string;
  chapterPath?: string;
}

const GLOSSARY: GlossaryEntry[] = [
  { term: "AB-SFC", definition: "Agent-Based Stock-Flow Consistent modelling. A simulation methodology where heterogeneous agents interact within an accounting framework where every financial asset is someone's liability.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "AUROC", definition: "Area Under the Receiver Operating Characteristic curve. Measures how well a classifier distinguishes between two classes (e.g., crisis vs. non-crisis). 1.0 = perfect, 0.5 = random.", chapter: "Ch. 12", chapterPath: "/accuracy" },
  { term: "Basel III", definition: "International banking regulation framework (BCBS d424). Sets minimum capital ratios (CET1), liquidity requirements (LCR, NSFR), and risk weight rules. Critically, assigns 0% risk weight to sovereign bonds.", chapter: "Ch. 2", chapterPath: "/ontology/parameters" },
  { term: "Batting Average", definition: "The fraction of historical crises where the model's predictions pass pre-registered acceptance criteria. GUHMM's primary aggregate accuracy metric.", chapter: "Ch. 11", chapterPath: "/validation" },
  { term: "BIS Credit Gap", definition: "The deviation of the credit-to-GDP ratio from its long-term trend (HP-filtered). The single best early warning indicator for banking crises (Drehmann & Tsatsaronis 2014).", chapter: "Ch. 8", chapterPath: "/monitoring" },
  { term: "Black-Litterman", definition: "A Bayesian portfolio optimisation framework (1992) that combines equilibrium returns with investor views. GUHMM uses it to translate scenario predictions into portfolio allocations.", chapter: "Ch. 10", chapterPath: "/opportunities" },
  { term: "Bounded Rationality", definition: "Agents make decisions using rules of thumb and limited information, rather than optimising with perfect foresight. A core post-Keynesian assumption in GUHMM.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "C6", definition: "The six central banks with permanent unlimited swap lines: Fed, ECB, BoE, BoJ, BoC, SNB. Their currencies form the top tier of the international monetary hierarchy.", chapter: "Ch. 4", chapterPath: "/network" },
  { term: "CET1 Ratio", definition: "Common Equity Tier 1 capital divided by risk-weighted assets. The primary measure of bank solvency under Basel III. Minimum 4.5% plus buffers.", chapter: "Ch. 7", chapterPath: "/risk" },
  { term: "Cohen's d", definition: "A standardised effect size measure. The difference between two means divided by pooled standard deviation. Used in GUHMM to quantify how much model predictions differ from benchmarks.", chapter: "Ch. 11", chapterPath: "/validation" },
  { term: "Contagion", definition: "The spread of financial distress from one institution or country to others through network connections, trade linkages, portfolio flows, or exchange rate channels.", chapter: "Ch. 12", chapterPath: "/accuracy" },
  { term: "CoVaR", definition: "Conditional Value-at-Risk (Adrian & Brunnermeier 2016). The system's VaR when a specific institution is in distress. High delta-CoVaR means that institution's failure disproportionately harms the system.", chapter: "Ch. 7", chapterPath: "/risk" },
  { term: "CRPS", definition: "Continuous Ranked Probability Score. Measures the quality of probabilistic forecasts by comparing the predicted distribution against the observed value. Lower = better.", chapter: "Ch. 11", chapterPath: "/validation" },
  { term: "DSGE", definition: "Dynamic Stochastic General Equilibrium. The dominant macroeconomic modelling framework used by central banks. Assumes rational expectations, representative agents, and market clearing. GUHMM rejects all three assumptions.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "DTW", definition: "Dynamic Time Warping. An algorithm that measures similarity between two time series that may vary in speed. GUHMM uses DTW to match current economic conditions against historical pre-crisis patterns.", chapter: "Ch. 8", chapterPath: "/monitoring" },
  { term: "DeLong Test", definition: "A nonparametric statistical test (DeLong et al. 1988) for comparing two AUROC values. Used in GUHMM to test whether its accuracy significantly exceeds BIS and ECB benchmarks.", chapter: "Ch. 12", chapterPath: "/accuracy" },
  { term: "Deflated Sharpe Ratio", definition: "The Sharpe Ratio corrected for selection bias and multiple testing (Bailey & Lopez de Prado 2014). Prevents claiming spurious performance from data mining.", chapter: "Ch. 10", chapterPath: "/opportunities" },
  { term: "Diebold-Mariano Test", definition: "A statistical test comparing forecast accuracy between two models. Used in GUHMM to determine if the model significantly outperforms random walk and AR(1) benchmarks.", chapter: "Ch. 11", chapterPath: "/validation" },
  { term: "Endogenous Money", definition: "Money is created by commercial banks when they make loans, not by central banks printing it (McLeay et al. 2014, Bank of England). GUHMM's Pillar 1.", chapter: "Ch. 1", chapterPath: "/ontology" },
  { term: "Forbes-Rigobon Adjustment", definition: "A correction (Forbes & Rigobon 2002) for the fact that correlation between markets increases during crises simply due to higher volatility, even without contagion. Applied in GUHMM's accuracy engine.", chapter: "Ch. 12", chapterPath: "/accuracy" },
  { term: "G-SIB", definition: "Global Systemically Important Bank. 29 banks designated by the FSB as critical to global financial stability. GUHMM models each individually with jurisdiction-specific parameters.", chapter: "Ch. 1", chapterPath: "/ontology" },
  { term: "Granger Causality", definition: "A statistical test for whether one time series helps predict another. GUHMM's Pillar 5 test confirmed that swap rates Granger-cause bond yields (p < 0.05), supporting the 'derivatives tail wags cash dog' hypothesis.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "Half-Kelly", definition: "Betting half the Kelly Criterion optimal fraction. Reduces variance at the cost of slightly lower expected growth. Standard practice for real-world position sizing.", chapter: "Ch. 10", chapterPath: "/opportunities" },
  { term: "Hierarchy Tax", definition: "The extra borrowing cost (in basis points) that countries outside the C6 swap line network must pay. Measures the structural penalty of being lower in the international monetary hierarchy.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "HQLA", definition: "High-Quality Liquid Assets. Under Basel III's Liquidity Coverage Ratio, sovereign bonds count as Level 1 HQLA with no haircut and no cap — a structural privilege that concentrates bank holdings in government debt.", chapter: "Ch. 2", chapterPath: "/ontology/parameters" },
  { term: "Keen-Goodwin ODE", definition: "A 3-dimensional ordinary differential equation system (Keen 1995) modelling the dynamics of wage share, employment, and debt ratio. Generates endogenous business cycles and debt crises.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "Kelly Criterion", definition: "A formula for optimal bet sizing that maximises long-run geometric growth of wealth: f* = edge / odds (Kelly 1956). GUHMM uses half-Kelly for safety.", chapter: "Ch. 10", chapterPath: "/opportunities" },
  { term: "KS Test", definition: "Kolmogorov-Smirnov test. A nonparametric test comparing two distributions. Used in GUHMM to compare simulated output distributions against historical data.", chapter: "Ch. 11", chapterPath: "/validation" },
  { term: "LCR", definition: "Liquidity Coverage Ratio. A Basel III requirement that banks hold enough HQLA to survive 30 days of stressed cash outflows. LCR >= 100%.", chapter: "Ch. 2", chapterPath: "/ontology/parameters" },
  { term: "LDI", definition: "Liability-Driven Investment. Pension fund strategy of matching asset duration to liability duration, typically using long-dated government bonds and interest rate swaps. Drives structural sovereign demand.", chapter: "Ch. 1", chapterPath: "/ontology" },
  { term: "Leontief IO", definition: "Input-output analysis (Leontief 1936). Models the production network as a matrix of inter-sector dependencies. A shock to one sector propagates to others through supply chains.", chapter: "Ch. 6", chapterPath: "/scenarios" },
  { term: "MES", definition: "Marginal Expected Shortfall (Acharya et al. 2017). The expected loss of a bank's equity on the worst days for the overall market. High MES = the bank is disproportionately exposed to systemic crashes.", chapter: "Ch. 7", chapterPath: "/risk" },
  { term: "Minsky Cycle", definition: "Hyman Minsky's Financial Instability Hypothesis: stability breeds complacency, which leads to excessive risk-taking (hedge -> speculative -> Ponzi finance), eventually producing a crisis.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "Monte Carlo", definition: "Running the simulation many times with different random seeds to build a distribution of outcomes. GUHMM reports percentile bands (p5/p25/p50/p75/p95) from MC replications.", chapter: "Ch. 6", chapterPath: "/scenarios" },
  { term: "NSFR", definition: "Net Stable Funding Ratio. A Basel III requirement ensuring banks fund long-term assets with stable funding. Sovereign bonds need only 5% stable funding vs. 65-85% for corporate assets.", chapter: "Ch. 2", chapterPath: "/ontology/parameters" },
  { term: "ODD Protocol", definition: "Overview, Design concepts, Details. The standard documentation format for agent-based models (Grimm et al. 2006, 2020). GUHMM follows ODD for reproducibility.", chapter: "Ch. 11", chapterPath: "/validation" },
  { term: "PageRank", definition: "An algorithm (Page et al. 1999) that measures node importance by the importance of nodes linking to it. Used in GUHMM to identify systemically important institutions in the financial network.", chapter: "Ch. 4", chapterPath: "/network" },
  { term: "PBO", definition: "Probability of Backtest Overfitting (Bailey et al. 2014). The probability that a strategy's good backtest performance is due to luck rather than genuine predictive power. Below 50% = likely real.", chapter: "Ch. 10", chapterPath: "/opportunities" },
  { term: "Post-Keynesian", definition: "A school of economic thought emphasising demand-driven output, fundamental uncertainty, endogenous money, and the instability of financial capitalism. GUHMM's theoretical foundation.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "Risk Weight", definition: "Under Basel III, each asset class carries a regulatory risk weight used to compute risk-weighted assets. Corporate loans: 65-150%. Sovereign bonds of C6 countries: 0%. This 0% is the core of GUHMM's Pillar 2.", chapter: "Ch. 2", chapterPath: "/ontology/parameters" },
  { term: "SFC", definition: "Stock-Flow Consistency. An accounting framework where every financial asset is someone's liability and all flows between sectors are explicitly tracked. Prevents the 'black holes' common in DSGE models.", chapter: "Ch. 5", chapterPath: "/simulation" },
  { term: "SRM", definition: "Simulation Run Manifest. A JSON export of each simulation run containing configuration, results, statistical tests, and a SHA-256 integrity hash. The machine-readable evidence record.", chapter: "App. A", chapterPath: "/runs" },
  { term: "SRISK", definition: "Systemic Risk Index (Brownlees & Engle 2017). The capital shortfall a bank would face in a severe market decline (40% drop over 6 months). Higher SRISK = more systemically dangerous.", chapter: "Ch. 7", chapterPath: "/risk" },
  { term: "Sovereign Privilege Stack", definition: "GUHMM's Pillar 2. The compound effect of Basel III (0% risk weight + Level 1 HQLA), Solvency II (0% spread charge), and pension LDI (duration matching mandate) creating tri-sectoral structural demand for sovereign bonds.", chapter: "Ch. 2", chapterPath: "/ontology/parameters" },
  { term: "Swap Line", definition: "An agreement between central banks to exchange currencies. The permanent unlimited swap lines between the C6 central banks (since 2013) create a tiered international monetary system.", chapter: "Ch. 4", chapterPath: "/network" },
  { term: "Traffic Light", definition: "A red/amber/green classification of financial stability indicators. Green = within normal range, amber = elevated risk, red = danger zone. Based on literature-grounded thresholds.", chapter: "Ch. 8", chapterPath: "/monitoring" },
  { term: "VaR", definition: "Value at Risk. The maximum expected loss over a given time horizon at a given confidence level (e.g., 95% VaR = loss exceeded only 5% of the time).", chapter: "Ch. 7", chapterPath: "/risk" },
  { term: "VIX", definition: "CBOE Volatility Index. Measures expected 30-day volatility of the S&P 500. Often called the 'fear index'. Used in GUHMM as one of 6 early warning indicators.", chapter: "Ch. 8", chapterPath: "/monitoring" },
  { term: "Welch t-test", definition: "A statistical test for comparing means of two samples with potentially unequal variances. Used in GUHMM to compare model predictions against observed outcomes.", chapter: "Ch. 11", chapterPath: "/validation" },
];

export function GlossaryPage() {
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    if (!search) return GLOSSARY;
    const q = search.toLowerCase();
    return GLOSSARY.filter(
      (e) =>
        e.term.toLowerCase().includes(q) ||
        e.definition.toLowerCase().includes(q),
    );
  }, [search]);

  // Group by first letter
  const grouped = useMemo(() => {
    const map = new Map<string, GlossaryEntry[]>();
    for (const entry of filtered) {
      const letter = entry.term[0].toUpperCase();
      if (!map.has(letter)) map.set(letter, []);
      map.get(letter)!.push(entry);
    }
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filtered]);

  return (
    <div className="space-y-6">
      <div>
        <div className="text-xs text-muted-foreground">Appendices</div>
        <h2 className="text-xl font-semibold tracking-tight">Glossary</h2>
        <p className="text-sm text-muted-foreground">
          Key terms used in the GUHMM Interactive Evidence System. Each entry
          links to the chapter where it is most relevant.
        </p>
      </div>

      <Input
        placeholder="Search terms..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="max-w-sm"
      />

      <div className="space-y-6">
        {grouped.map(([letter, entries]) => (
          <div key={letter}>
            <h3 className="mb-2 border-b border-border pb-1 text-lg font-bold text-primary">
              {letter}
            </h3>
            <dl className="space-y-3">
              {entries.map((e) => (
                <div key={e.term}>
                  <dt className="font-medium">
                    {e.term}
                    {e.chapter && e.chapterPath && (
                      <Link
                        to={e.chapterPath}
                        className="ml-2 text-xs text-primary hover:underline"
                      >
                        {e.chapter}
                      </Link>
                    )}
                  </dt>
                  <dd className="text-sm text-muted-foreground">
                    {e.definition}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        ))}
      </div>

      {filtered.length === 0 && (
        <p className="py-8 text-center text-muted-foreground">
          No terms match &ldquo;{search}&rdquo;
        </p>
      )}

      <p className="text-xs text-muted-foreground">
        {GLOSSARY.length} terms | Muhammad Aftab Ali | Cambridge Journal of
        Economics
      </p>
    </div>
  );
}
