# GUHMM V2 — Frontend Architecture

## Overview

React 19 SPA serving the GUHMM evidence system. Dark-themed data dashboard reading from FastAPI backend via `/api/v1` REST endpoints. All state is server-side (TanStack Query) — no client-side simulation logic. 59 source files: pages, components, hooks, API layer, Sigma.js graph, risk dashboard, simulation lab, scenario pipeline, validation dashboard, historical accuracy (Sprint 40: 6-panel accuracy dashboard with AUROC hero, benchmark comparison, per-crisis heatmap, channel ablation, model evolution, contagion diagnostics), live monitoring, country detail, ML early warning, opportunities.

**Stack:** React 19 + TypeScript (strict) + Vite 8 + Tailwind CSS v4 + TanStack Query v5
**Package manager:** pnpm
**Dev server:** `pnpm dev` (port 5173, proxies `/api` to `localhost:8000`)
**Build:** `pnpm build` (tsc + vite, production bundle ~983KB)

## Directory Structure

```
frontend/src/
├── main.tsx                          # React DOM entry
├── App.tsx                           # Router + QueryClient setup
├── index.css                         # Tailwind v4 @theme tokens (dark mode)
├── pages/                            # Route components (one per route)
│   ├── dashboard.tsx                 # / — health, ontology summary, tier chart
│   ├── runs.tsx                      # /runs — paginated run browser
│   ├── run-detail.tsx                # /runs/:runId — config, SFC, time series, events, benchmarks
│   ├── ontology.tsx                  # /ontology — institution table, 5 filters, tier chart
│   ├── institution-detail.tsx        # /ontology/institutions/:id — LEI, BIC, G-SIB bucket
│   ├── parameters.tsx                # /ontology/parameters — type/jurisdiction filters
│   ├── parameter-detail.tsx          # /ontology/parameters/:id — legal basis provenance
│   ├── legal.tsx                     # /legal — jurisdiction/document_type filters
│   ├── legal-detail.tsx              # /legal/:id — linked parameters
│   ├── network.tsx                   # /network — Sigma.js WebGL graph
│   ├── risk-dashboard.tsx            # /risk — SRISK chart, CoVaR/MES tables, summary cards
│   ├── simulation-lab.tsx            # /simulation — parameter sliders, presets, counterfactual
│   ├── scenarios.tsx                 # /scenarios — Scenario Runner: 23 crisis cards, run pipeline
│   ├── scenario-results.tsx          # /scenarios/:jobId — Results: stages, verdicts, trajectory charts
│   ├── validation-dashboard.tsx      # /validation — batting average hero, benchmark BarChart, cross-validation heatmap, per-crisis cards
│   ├── historical-accuracy.tsx       # /accuracy — AUROC comparison, significance table, region breakdown, summary
│   ├── live-dashboard.tsx            # /monitoring — traffic light grid, alert feed, ingestion
│   ├── country-detail.tsx            # /monitoring/:countryCode — EWS gauges, forward projection, patterns
│   ├── early-warning-ml.tsx          # /early-warning-ml — ML crisis probability, feature importance, regime transitions, model comparison (layperson-friendly)
│   └── opportunities.tsx             # /opportunities — model-vs-market divergences, Kelly signals, backtest equity curve (layperson-friendly)
├── components/
│   ├── layout/
│   │   ├── root-layout.tsx           # Sidebar + content area wrapper
│   │   ├── nav-sidebar.tsx           # Fixed left nav with route links
│   │   └── page-header.tsx           # Title + description header
│   ├── network/                      # Sprint 33 graph components
│   │   ├── graph-container.tsx       # GraphLoader: builds graphology graph from API data
│   │   ├── graph-events.tsx          # Hover highlighting (reducer pattern), click handler
│   │   ├── graph-controls.tsx        # Color/size/layout/filter controls panel
│   │   ├── graph-legend.tsx          # Color legend overlay
│   │   ├── node-detail-panel.tsx     # Right sidebar on node click
│   │   └── contagion-path.tsx        # Contagion path overlay
│   └── ui/                           # Lightweight primitives (no external UI lib)
│       ├── card.tsx                   # Card, CardHeader, CardTitle, CardContent
│       ├── badge.tsx                  # Variants: default, secondary, destructive, outline
│       ├── table.tsx                  # Semantic table components
│       ├── input.tsx                  # Text input
│       ├── select.tsx                # Dropdown select
│       └── skeleton.tsx              # Loading placeholder
├── hooks/                            # TanStack Query hooks (one file per API domain)
│   ├── use-health.ts                 # useHealth()
│   ├── use-runs.ts                   # useRuns(), useRunDetail(), useAnalysis(), useBenchmarks(), useDistributions(), useEvents()
│   ├── use-ontology.ts              # useOntologySummary(), useInstitutions(), useInstitutionDetail(), useParameters(), useParameterDetail(), useRelationships(), useLegalBases(), useLegalBasisDetail()
│   ├── use-network.ts               # useNetworkGraph(), useCentrality(), useCommunities(), useContagionPath(), useNeighborhood()
│   ├── use-risk.ts                  # useSystemicRisk()
│   ├── use-simulation-lab.ts        # useSimulationParameters(), useScenarioPresets(), useCounterfactual(), useSavedScenarios(), useSaveScenario()
│   ├── use-scenarios.ts             # useScenarioLibrary(), useScenarioDetail(), useRunScenario(), usePipelineJobs(), useJobResults(), useJobTrajectories()
│   ├── use-validation.ts            # useCampaignStatus(), useBattingAverage(), useBenchmarkComparison(), useCrossValidationMatrix(), useComputeStatus(), useStartCampaign()
│   ├── use-monitoring.ts            # useMonitoringState(), useCountryState(), useTrafficLightGrid(), useAlerts(), useForwardProjection(), usePatternMatch(), useIngestionStatus(), useTriggerIngestion(), useMonitoringStream()
│   └── use-ml.ts                    # useSurrogateStatus(), useEarlyWarningOverview(), useEarlyWarningCountry(), useRegimeTransitions(), useOpportunities(), useTradeSignals(), useBacktestResults()
└── lib/
    ├── api.ts                        # Typed fetch wrapper — all API endpoints + response interfaces
    ├── utils.ts                      # cn() helper (clsx + twMerge)
    └── graph-utils.ts                # Graph color/size/layout utilities for Sigma.js
```

## Key Patterns

### API Layer (`lib/api.ts`)
- Central typed fetch wrapper: `fetchJson<T>(path)` with error handling
- All response types defined as TypeScript interfaces
- Base URL: `/api/v1` (proxied to backend in dev, same-origin in prod)
- GET-only until Sprint 34 — Sprint 34 adds first POST endpoint (`postCounterfactual`) via `useMutation`

### Data Fetching (TanStack Query)
- Every API call wrapped in a `useQuery()` hook
- Query keys: `[domain, action, ...params]` for cache invalidation
- `enabled` guards prevent queries with null/undefined params
- Default: `retry: 1`, `refetchOnWindowFocus: false`
- `staleTime` varies: 30s for volatile data, 60s for stable data

### Styling (Tailwind v4 CSS-First)
- No `tailwind.config.js` — all tokens in `index.css` `@theme` block
- Plugin: `@tailwindcss/vite` (build-time integration)
- Dark theme: `background: #09090b`, `foreground: #fafafa`, `primary: #3b82f6`
- Monospace: JetBrains Mono
- All UI components use `cn()` for class merging

### UI Components
- Hand-rolled primitives — no shadcn, Radix, or MUI dependency
- All accept `className` prop, spread HTML attributes
- Pattern: `function Component({ className, ...props })` + `cn()` merge

### Graph Visualization (Sprint 33)
- **Engine:** Sigma.js v3 (WebGL renderer) + graphology (data model)
- **React binding:** `@react-sigma/core` SigmaContainer
- **CRITICAL:** Must pass `MultiDirectedGraph` instance to `SigmaContainer` `graph` prop — GUHMM institutions have multiple relationship types between same node pairs
- **Reducer pattern:** Hover highlighting via `setSetting({ nodeReducer, edgeReducer })` — dims non-adjacent nodes/edges
- **Layouts:** ForceAtlas2, circular, tier-rings (custom radial by tier)
- **Interactivity:** Click node -> right sidebar detail panel, contagion path analysis

### Routing
- React Router v7 with nested routes under `RootLayout`
- 22 routes total (17 top-level + 5 detail views with `:id` / `:countryCode` params)
- Fixed sidebar navigation with Lucide icons
- Active state highlighting via `NavLink`
- Sprint 36 adds: `/scenarios` (Scenario Runner), `/scenarios/:jobId` (Results)
- Sprint 37 adds: `/validation` (Validation Dashboard), `/accuracy` (Historical Accuracy)
- Sprint 38 adds: `/monitoring` (Live Dashboard), `/monitoring/:countryCode` (Country Detail)
- Sprint 39 adds: `/early-warning-ml` (Crisis Warning), `/opportunities` (Opportunities & Signals)
- Sprint 40 enhances: `/accuracy` (Historical Accuracy — rewritten from ~300 to ~600 lines: AUROC hero, benchmark BarChart, per-crisis heatmap, channel ablation, model evolution LineChart, contagion diagnostics)

## Development Workflow

### Running locally
```bash
# Terminal 1: Backend
cd /c/ClaudeProjects/GUHMM/V2
PYTHONPATH=src python -m uvicorn guhmm.api.main:app --reload --port 8000

# Terminal 2: Frontend
cd /c/ClaudeProjects/GUHMM/V2/frontend
pnpm dev
```
Frontend at `http://localhost:5173`, API proxied to `http://localhost:8000`.

### Visual review
Playwright MCP (via Chrome) for automated visual review of all routes. Backend + frontend must both be running.

### Build verification
```bash
cd /c/ClaudeProjects/GUHMM/V2/frontend
pnpm build    # tsc + vite — must produce zero TS errors
```

## Adding New Pages (Sprint 35+)

1. **API types:** Add response interfaces to `lib/api.ts`, add fetch functions
2. **Hook:** Create or extend hook file in `hooks/` with `useQuery()` wrappers
3. **Page component:** Create in `pages/`, use hooks for data, Skeleton for loading
4. **Route:** Add to `App.tsx` router, nested under RootLayout
5. **Navigation:** Add link to `nav-sidebar.tsx` with Lucide icon
6. **Tests:** API endpoint tests in `tests/test_api_sprintNN.py`

## Dependencies (Key)

| Package | Version | Purpose |
|---------|---------|---------|
| react | 19.2.4 | UI framework |
| react-router-dom | 7.14.0 | SPA routing |
| @tanstack/react-query | 5.96.2 | Server state caching |
| @tanstack/react-table | 8.21.3 | Table component |
| tailwindcss | 4.2.2 | CSS framework (v4 CSS-first) |
| recharts | 3.8.1 | Charts (bar, line, area — trajectory bands) |
| sigma | 3.0.2 | WebGL graph rendering |
| graphology | 0.26.0 | Graph data structure |
| @react-sigma/core | 5.0.6 | React-Sigma binding |
| lucide-react | 1.7.0 | Icons |

## Sprint File History

- **Sprint 33 Frontend Files (10 new, ~1,256 lines):** pages/network.tsx, components/network/graph-container.tsx, graph-events.tsx, graph-controls.tsx, node-detail-panel.tsx, contagion-path.tsx, graph-legend.tsx, hooks/use-network.ts, lib/graph-utils.ts + modified lib/api.ts
- **Sprint 34 Frontend Files (10 new/modified, ~890 lines):** pages/risk-dashboard.tsx, pages/simulation-lab.tsx, hooks/use-risk.ts, hooks/use-simulation-lab.ts + modified lib/api.ts (~150 lines), App.tsx, nav-sidebar.tsx
- **Sprint 35 Frontend Files (3 modified, ~60 lines):** hooks/use-simulation-lab.ts (+2 hooks: useSavedScenarios, useSaveScenario), lib/api.ts (+2 types: SavedScenarioResponse, ScenarioComparisonResponse + 2 fetch functions), pages/simulation-lab.tsx (reflexivity section label with Soros/Brock-Hommes attribution)
- **Sprint 36 Frontend Files (3 new, 3 modified, ~550 lines):** pages/scenarios.tsx (Scenario Runner: 23 crisis cards, severity filter, run button), pages/scenario-results.tsx (Results: pipeline stages, acceptance criteria, Recharts AreaChart trajectory bands p5-p95, calibrated params), hooks/use-scenarios.ts (6 hooks: useScenarioLibrary, useScenarioDetail, useRunScenario, usePipelineJobs, useJobResults, useJobTrajectories) + modified lib/api.ts (+6 types, +7 fetch functions), App.tsx (+2 routes), nav-sidebar.tsx (+1 link: Scenario Runner/History icon)
- **Sprint 37 Frontend Files (3 new, 3 modified, ~550 lines):** pages/validation-dashboard.tsx (batting avg hero, benchmark BarChart, cross-validation heatmap, per-crisis cards), pages/historical-accuracy.tsx (AUROC comparison, significance table, region breakdown, summary), hooks/use-validation.ts (6 hooks: useCampaignStatus, useBattingAverage, useBenchmarkComparison, useCrossValidationMatrix, useComputeStatus, useStartCampaign) + modified lib/api.ts (+6 types, +7 fetch functions), App.tsx (+2 routes), nav-sidebar.tsx (+2 links: Validation/Accuracy icons)
- **Sprint 38 Frontend Files (3 new, 3 modified, ~500 lines):** pages/live-dashboard.tsx (summary cards, traffic light grid 20×6, alert feed, ingestion panel), pages/country-detail.tsx (regime cards, 6 EWS gauges with threshold bars, forward projection AreaChart p5/p50/p95, DTW pattern match cards), hooks/use-monitoring.ts (8 TanStack Query hooks: useMonitoringState, useCountryState, useTrafficLightGrid, useAlerts, useForwardProjection, usePatternMatch, useIngestionStatus, useTriggerIngestion + 1 SSE hook: useMonitoringStream via EventSource API) + modified lib/api.ts (+120 lines: 12 monitoring interfaces, 9 fetch functions), App.tsx (+2 routes), nav-sidebar.tsx (+1 link: Activity icon)
- **Sprint 39 Frontend Files (3 new, 3 modified, ~800 lines):** pages/early-warning-ml.tsx (layperson-friendly Crisis Warning: summary cards with AUROC/risk counts/average crisis chance/surrogate R², crisis probability table 20 countries × 4 horizons with green/amber/red badges, feature importance bar chart with featureExplainers dictionary for plain-language descriptions, regime transition card with probability bars + most likely path, model comparison table RF vs GBM vs logistic at 4 horizons), pages/opportunities.tsx (layperson-friendly Opportunities: active signals/average confidence/backtest score/overfitted summary cards, Kelly Criterion explainer in plain English, opportunities table with [?] tooltips on every column header: Asset Type/Direction/Gap/Confidence, sized signals table with position size/expected return/Sharpe, Recharts LineChart equity curve with dark theme, backtest metrics card with 6 metrics + plain-language explanations for each), hooks/use-ml.ts (7 TanStack Query hooks: useSurrogateStatus, useEarlyWarningOverview, useEarlyWarningCountry, useRegimeTransitions, useOpportunities, useTradeSignals, useBacktestResults — staleTime 30s volatile/60s stable) + modified lib/api.ts (+150 lines: 12 ML interfaces including SurrogateStatusResponse, CrisisProbabilityResponse, CrisisProbabilityOverviewResponse, RegimeTransitionEntry/Response, OpportunityEntry/Response, TradeSignalEntry/Response, BacktestResultsResponse + 7 fetch functions), App.tsx (+2 routes: /early-warning-ml, /opportunities), nav-sidebar.tsx (+2 links: BrainCircuit "Crisis Warning" + TrendingUp "Opportunities" icons)
- **Sprint 40 Frontend Files (1 new, 3 modified, ~600 lines):** pages/historical-accuracy.tsx (REWRITTEN ~300→~600 lines: 6-panel accuracy dashboard — AUROCHeroCard with CI/batting average/DeLong/verdict badges, BenchmarkComparison Recharts BarChart GUHMM vs BIS vs ECB vs baselines, PerCrisisHeatmap 23-row table with predicted/actual/RMSE/CRPS/verdict, ChannelDecomposition horizontal BarChart for ablation delta + significance, ModelEvolution LineChart sprint-by-sprint AUROC with BIS reference, ContagionDiagnostics 3-column Forbes-Rigobon/PC1/hierarchy-tax — includes verdictExplainers dictionary, Tip hover component, verdictBadge color helper), hooks/use-accuracy.ts (NEW: 6 TanStack Query hooks: useAccuracyReport, useAccuracyPerCrisis, useAccuracyAUROCComparison, useAccuracyChannelDecomposition, useAccuracyModelEvolution, useAccuracyContagionDiagnostics — 60s staleTime) + modified lib/api.ts (+130 lines: 11 accuracy interfaces + 6 fetch functions)
