/**
 * Landing page — "Why GUHMM Exists"
 *
 * Genesis narrative, 6 pillars, model comparison, chapter map,
 * system stats, and honest caveat about synthetic evaluation data.
 */

import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { useHealth } from "@/hooks/use-health";
import { useOntologySummary } from "@/hooks/use-ontology";
import { SYNTHETIC_DATA_CAVEAT } from "@/lib/publication";
import { getAllChapters } from "@/lib/chapters";
import {
  Building2,
  Settings2,
  Scale,
  GitBranch,
  SlidersHorizontal,
  History,
  ShieldAlert,
  Activity,
  BrainCircuit,
  TrendingUp,
  CheckCircle2,
  BarChart3,
  PlayCircle,
} from "lucide-react";

const PILLAR_DATA = [
  {
    number: 1,
    name: "Credit-Money",
    short: "97% of money created as bank debt",
    detail:
      "Banks create money when they make loans — the loan and deposit appear simultaneously on the balance sheet. The interest owed is never created, requiring perpetual credit expansion. This is not a theory; it is how the Bank of England describes the monetary system (McLeay et al. 2014).",
    citation: "McLeay, Radia & Thomas (2014), BoE Quarterly Bulletin",
    color: "text-blue-400",
  },
  {
    number: 2,
    name: "Sovereign Privilege Stack",
    short: "Basel III 0% risk weight + Solvency II 0% spread charge + LDI",
    detail:
      "Three regulatory frameworks create compound structural demand for government bonds: Basel III assigns them 0% risk weight, Solvency II exempts them from spread risk charges, and pension regulations mandate duration matching with long-dated sovereign debt. The effect is multiplicative, not additive.",
    citation: "BCBS d424 (2017); Solvency II Delegated Regulation (2015)",
    color: "text-green-400",
  },
  {
    number: 3,
    name: "Primary Dealer Oligopoly",
    short: "8 banks straddle 6 sovereign markets",
    detail:
      "JPMorgan, Citigroup, Goldman Sachs, Morgan Stanley, HSBC, Barclays, BNP Paribas, and Deutsche Bank simultaneously act as primary dealers across multiple jurisdictions. They are the transmission mechanism between monetary policy and bond markets — individually modelled, never aggregated.",
    citation: "Duffie (2012), Market Making Under the Proposed Volcker Rule",
    color: "text-yellow-400",
  },
  {
    number: 4,
    name: "C6 Swap Line Hierarchy",
    short: "Permanent unlimited lines create a tiered monetary system",
    detail:
      "Since October 2013, the Federal Reserve maintains permanent unlimited swap lines with the ECB, Bank of England, Bank of Japan, Bank of Canada, and Swiss National Bank. Countries outside this network pay a 'hierarchy tax' — approximately 726 basis points higher borrowing costs.",
    citation: "Mehrling (2015), Elasticity and Discipline in the Global Swap Network",
    color: "text-purple-400",
  },
  {
    number: 5,
    name: "OTC Price Discovery",
    short: "Derivatives lead cash bond yields",
    detail:
      "The $699 trillion OTC derivatives market, dominated by the same 8 primary dealers, may drive price discovery in cash bond markets rather than the other way around. GUHMM confirmed this computationally: swap rates Granger-cause bond yields at p < 0.05 (Sprint 24).",
    citation: "Granger causality confirmed p < 0.05 (GUHMM Sprint 24)",
    color: "text-orange-400",
  },
  {
    number: 6,
    name: "Intervention Asymmetry",
    short: "CB balance sheets: $5T to $25T+, QE speed >> QT speed",
    detail:
      "Central bank balance sheets expanded from $5 trillion before 2008 to over $25 trillion at peak, while real wages stagnated. Intervention speed (crisis response) vastly exceeds withdrawal speed (normalisation). The asymmetry creates a structural ratchet.",
    citation: "Borio (2014), The Financial Cycle and Macroeconomics",
    color: "text-red-400",
  },
];

const COMPARISON_TABLE = [
  {
    feature: "Endogenous money creation",
    guhmm: true,
    dsge: false,
    abm: "Partial",
  },
  {
    feature: "Heterogeneous banks (29 G-SIBs)",
    guhmm: true,
    dsge: false,
    abm: "Partial",
  },
  {
    feature: "Sovereign privilege stack",
    guhmm: true,
    dsge: false,
    abm: false,
  },
  {
    feature: "Primary dealer oligopoly",
    guhmm: true,
    dsge: false,
    abm: false,
  },
  {
    feature: "OTC derivatives price discovery",
    guhmm: true,
    dsge: false,
    abm: false,
  },
  {
    feature: "Central bank swap line hierarchy",
    guhmm: true,
    dsge: false,
    abm: false,
  },
  {
    feature: "Cross-country contagion (4 channels)",
    guhmm: true,
    dsge: false,
    abm: "Partial",
  },
  {
    feature: "Stock-flow consistency (by construction)",
    guhmm: true,
    dsge: false,
    abm: "Partial",
  },
  {
    feature: "20-sector production network",
    guhmm: true,
    dsge: "Partial",
    abm: "Partial",
  },
  {
    feature: "23-crisis historical validation",
    guhmm: true,
    dsge: false,
    abm: false,
  },
];

const CHAPTER_ICONS: Record<string, React.ElementType> = {
  "/ontology": Building2,
  "/ontology/parameters": Settings2,
  "/legal": Scale,
  "/network": GitBranch,
  "/simulation": SlidersHorizontal,
  "/scenarios": History,
  "/risk": ShieldAlert,
  "/monitoring": Activity,
  "/early-warning-ml": BrainCircuit,
  "/opportunities": TrendingUp,
  "/validation": CheckCircle2,
  "/accuracy": BarChart3,
  "/runs": PlayCircle,
};

function cellMark(val: boolean | string) {
  if (val === true) return <span className="text-green-400 font-bold">Yes</span>;
  if (val === false) return <span className="text-red-400/60">No</span>;
  return <span className="text-yellow-400">{val}</span>;
}

export function DashboardPage() {
  const health = useHealth();
  const summary = useOntologySummary();
  const chapters = getAllChapters().filter((c) => c.number !== "");

  return (
    <ChapterWrapper chapterPath="/">
      {/* Genesis Narrative */}
      <Card>
        <CardContent className="py-5 space-y-4">
          <p className="text-sm leading-relaxed">
            The 2008 Global Financial Crisis revealed a fundamental gap in
            macroeconomic modelling. DSGE models — the workhorses of central bank
            forecasting — failed to predict the crisis because they assume
            representative agents, rational expectations, and equilibrium
            clearing. These assumptions exclude precisely the institutional
            features that caused the crisis: leveraged banks creating
            credit-money, regulatory privileges that concentrate sovereign bond
            demand, primary dealer oligopolies that dominate price discovery, and
            central bank swap lines that create a hierarchical international
            monetary system.
          </p>
          <p className="text-sm leading-relaxed">
            GUHMM addresses this gap by modelling all six features
            simultaneously in a stock-flow consistent framework where every
            financial asset is someone's liability — enforced by construction,
            not assumption. The model contains 767 institutions across 17
            regulatory tiers, 16 heterogeneous agent types with post-Keynesian
            behavioural rules, and endogenous 4-channel cross-country contagion
            across 20 countries.
          </p>
          <p className="text-sm leading-relaxed">
            This interactive evidence system allows you to explore the
            institutional architecture, run historical crisis simulations,
            examine early warning signals, and evaluate the model's accuracy
            against 23 historical crises from 1973 to 2023. Every result shown
            here is generated from the computational framework described in the
            accompanying paper.
          </p>
        </CardContent>
      </Card>

      {/* Honest caveat */}
      <div className="rounded-lg border border-yellow-500/30 bg-yellow-500/5 px-4 py-3">
        <p className="text-xs font-medium text-yellow-400">Important caveat</p>
        <p className="mt-1 text-xs leading-relaxed text-yellow-400/80">
          {SYNTHETIC_DATA_CAVEAT}
        </p>
      </div>

      {/* 6 Pillars */}
      <div>
        <h3 className="mb-3 text-sm font-semibold">
          The 6 Pillars — What No Other Model Combines
        </h3>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {PILLAR_DATA.map((p) => (
            <Card key={p.number}>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">
                  <span className={`mr-2 ${p.color}`}>{p.number}.</span>
                  {p.name}
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                <p className="text-xs font-medium text-muted-foreground">
                  {p.short}
                </p>
                <p className="text-xs leading-relaxed text-muted-foreground/80">
                  {p.detail}
                </p>
                <p className="text-[10px] italic text-muted-foreground/60">
                  {p.citation}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>

      {/* Comparison table */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">
            What Makes GUHMM Different
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs text-muted-foreground">
                  <th className="pb-2 pr-4">Feature</th>
                  <th className="pb-2 pr-4 text-center">GUHMM</th>
                  <th className="pb-2 pr-4 text-center">DSGE</th>
                  <th className="pb-2 text-center">Standard ABM</th>
                </tr>
              </thead>
              <tbody>
                {COMPARISON_TABLE.map((row) => (
                  <tr key={row.feature} className="border-b border-border/30">
                    <td className="py-1.5 pr-4 text-muted-foreground">
                      {row.feature}
                    </td>
                    <td className="py-1.5 pr-4 text-center">
                      {cellMark(row.guhmm)}
                    </td>
                    <td className="py-1.5 pr-4 text-center">
                      {cellMark(row.dsge)}
                    </td>
                    <td className="py-1.5 text-center">
                      {cellMark(row.abm)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-muted-foreground">
            DSGE: Dynamic Stochastic General Equilibrium (Smets-Wouters, FRB/US,
            COMPASS). ABM: Agent-Based Models (EURACE, BeforeIT.jl, DebtRank).
          </p>
        </CardContent>
      </Card>

      {/* Chapter Map */}
      <div>
        <h3 className="mb-3 text-sm font-semibold">
          What You'll Find Here — 12 Chapters + Appendices
        </h3>
        <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
          {chapters.map((ch) => {
            const Icon = CHAPTER_ICONS[ch.path];
            return (
              <Link
                key={ch.path}
                to={ch.path}
                className="flex items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors hover:bg-muted/50"
              >
                {Icon && <Icon className="h-4 w-4 shrink-0 text-primary/70" />}
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
                      {ch.number}
                    </Badge>
                    <span className="truncate font-medium">{ch.title}</span>
                  </div>
                  <div className="mt-0.5 text-xs text-muted-foreground truncate">
                    {ch.part}
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      </div>

      {/* System Stats */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">The Numbers</CardTitle>
        </CardHeader>
        <CardContent>
          {health.isLoading || summary.isLoading ? (
            <Skeleton className="h-20 w-full" />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-6">
              <div className="text-center">
                <div className="text-2xl font-bold">
                  {summary.data?.total_institutions ?? "767"}
                </div>
                <div className="text-xs text-muted-foreground">
                  Institutions
                </div>
                <div className="text-[10px] text-muted-foreground/60">
                  across 17 tiers
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold">
                  {summary.data?.total_parameters ?? "235"}
                </div>
                <div className="text-xs text-muted-foreground">Parameters</div>
                <div className="text-[10px] text-muted-foreground/60">
                  with legal provenance
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold">
                  {summary.data?.total_relationships ?? "1,840"}
                </div>
                <div className="text-xs text-muted-foreground">
                  Relationships
                </div>
                <div className="text-[10px] text-muted-foreground/60">
                  network edges
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold">20</div>
                <div className="text-xs text-muted-foreground">Countries</div>
                <div className="text-[10px] text-muted-foreground/60">
                  C6 + G20 + EM
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold">16</div>
                <div className="text-xs text-muted-foreground">Agent Types</div>
                <div className="text-[10px] text-muted-foreground/60">
                  heterogeneous
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold">86</div>
                <div className="text-xs text-muted-foreground">
                  API Endpoints
                </div>
                <div className="text-[10px] text-muted-foreground/60">
                  {health.data?.status === "ok" ? (
                    <Badge variant="default" className="text-[10px] px-1 py-0">
                      online
                    </Badge>
                  ) : (
                    "v" + (health.data?.version ?? "2.0")
                  )}
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </ChapterWrapper>
  );
}
