# GUHMM V2 — Tech Stack (Detailed)

## Julia 1.12.5 — Simulation Engine

**Package location:** `engine/`
**Entry point:** `engine/src/GUHMM.jl`
**Test command:** `julia --project=engine engine/test/runtests.jl`

### Key Dependencies (from Project.toml)
- `DifferentialEquations.jl` — Keen-Goodwin 3D ODE, Tsit5() solver (5th-order Runge-Kutta)
- `Agents.jl` v6.2.10 — agent-based modeling framework (V2 Phase B)
- `DataFrames.jl` — simulation results storage
- `Distributions.jl` — stochastic processes, noise generation
- `LibPQ.jl` — PostgreSQL connection from Julia (opt-in, Sprint 29)
- `JSON3.jl` — SRM serialization + Python-Julia bridge
- `SHA` — SHA-256 integrity hashing for SRM files (Sprint 29, stdlib)
- `Dates` — ISO-8601 timestamps for evidence system (Sprint 29, stdlib)
- `UUIDs` — Unique run identifiers for Layer 4 registry (Sprint 29, stdlib)
- `Random`, `Statistics`, `LinearAlgebra` — stdlib

### Julia Module Structure
```
GUHMM (parent module)
├── HouseholdMod      — Household struct + consumption, disposable_income, net_worth
├── FirmMod           — Firm struct + profit_rate, investment, net_worth
├── BankMod           — BankAgent struct + risk_weighted_assets, cet1_ratio, hqla, lcr, nsfr, max_new_lending
├── CentralBankMod    — CentralBank struct + policy operations
├── GovernmentMod     — Government struct + fiscal operations
├── RestOfWorldMod    — RestOfWorld struct + capital_flow
├── InsurerMod        — InsuranceAgent struct + own_funds, scr, solvency_ratio
├── PensionMod        — PensionAgent struct + funding_ratio
├── KeenODEMod        — KeenParameters, keen_system!, solve_keen, keen_equilibria
├── LedgerMod         — Ledger, LedgerEntry, transfer!, create_loan!, verify_sfc!
├── SimulationMod     — GUHMMSimulation, SimulationConfig, run_simulation, step!, init_simulation, record_results! (Sprint 45)
├── MultiCountryMod   — CountryConfig, MultiCountrySimulation, hierarchy tax (20 countries), extract_country_state!, apply_contagion_effects! (Sprint 45)
├── MonteCarloMod     — Scenario, MonteCarloConfig, run_monte_carlo
├── RepoMarketMod     — RepoMarket, update_repo_rate!, repo_funding_cost (Sprint 29)
├── SerializationMod  — SRMMetadata, SimulationRunManifest, build_srm, export_srm_to_file (Sprint 29)
├── EvidenceDBMod     — write_srm_to_db!, list_runs, verify_db_integrity (Sprint 29)
├── OptionsPricerMod  — Black-Scholes pricing, Greeks (delta/gamma/vega/theta/rho), implied volatility
├── VaREngineMod      — VaRResult, historical_var, parametric_var, expected_shortfall, component_var, stress_var
├── RiskParityMod     — RiskParityResult, risk_parity_weights, portfolio_risk, risk_contributions
├── ReflexivityMod    — ReflexivityModule, update_sentiment!, sentiment_index, chartist_weight (Sprint 35)
├── BlackLittermanMod — BlackLittermanResult, black_litterman_posterior, implied_equilibrium_returns (Sprint 35)
│   # Sprint 37 additions:
├── ValidationTestsMod — KS test, Welch t-test, Cohen's d, CRPS, DM test (Sprint 37)
├── BenchmarksMod     — Random walk, AR(1), mean benchmarks (Sprint 37)
├── CampaignMod       — Systematic validation campaign engine (Sprint 37)
│   # Sprint 38 additions:
├── PatternMatchingMod — DTW, cosine similarity, pre-crisis library, forward projection (Sprint 38)
│   # Sprint 39 additions:
├── CorpusExportMod    — ML corpus export, CPU-parallel training data generation (Sprint 39)
│   # Sprint 40 additions:
├── ExposureMatrixMod  — Cross-border bank exposure matrix (BIS CBS), trade matrix (UN Comtrade), 20 countries (Sprint 40)
├── ContagionMod       — 4-channel contagion engine: financial (Allen & Gale), trade (Eichengreen), portfolio (Rey/Calvo), FX (Dornbusch) (Sprint 40)
└── ContagionCouplerMod — Contagion-coupled multi-country simulation, sudden stops, global cycle PC1 (Sprint 40)
```

### CRITICAL: Export Pattern (Bug Fix from Sprint 15)
Shared function names (net_worth, financial_assets, financial_liabilities, total_sovereign_demand) are exported via dispatch wrappers in GUHMM.jl, NOT via `using .SubModule`. This avoids Julia 1.12 ambiguous binding errors. Pattern:
```julia
import .HouseholdMod   # NOT using
net_worth(h::Household) = HouseholdMod.net_worth(h)
net_worth(f::Firm) = FirmMod.net_worth(f)
# ... one per agent type
```

---

## Python 3.12.10 — Ontology + Data + API

### V1 Codebase (reference: C:\ClaudeProjects\GUHMM\V1\)
- 68 files, 12 modules, 21,423 LOC
- Package: `uhmm_ontology/`
- Key modules: core/, data/, db/, model/, measurements/, verification/, pipeline/, dashboard/, tests/, export/, graph/

### V2 Python Dependencies
- `psycopg2-binary` — PostgreSQL connection
- `neo4j` — Neo4j driver
- `fastapi` + `uvicorn` — REST API (Phase C)
- `juliacall` — Python-Julia bridge
- `rdflib` — FIBO OWL alignment (Sprint 21)
- `black-it` — ABM calibration (Sprint 30)
- `SALib` — Sobol sensitivity analysis (Sprint 30)
- `sdmx1`, `fredapi`, `ecbdata` — data fetchers (macro pipeline)
- `yfinance` — free market data (equities, FX, commodities, vol indices)
- `pandas-datareader` — macro data bridge (FRED, World Bank, OECD)
- `dash`, `plotly` — V1 dashboard (being replaced by React in Phase C)

---

## PostgreSQL 17 + TimescaleDB

**Connection:** localhost:5432
**Database:** guhmm_v2

### Schema (from Sprint 14 migration + Sprint 29 evidence system)
```sql
-- Core ontology tables
institutions (id UUID PK, name, acronym, type, tier, jurisdiction, is_gsib, gsib_bucket, lei, bic, ...)
parameters (id UUID PK, name, value, parameter_type, jurisdiction, legal_basis_id, ...)
relationships (id UUID PK, source_id FK, target_id FK, relationship_type, ...)
parameter_institutions (parameter_id FK, institution_id FK)  -- 3,264 links
legal_bases (id UUID PK, name, document_type, jurisdiction, effective_date, url, ...)

-- TimescaleDB hypertables
parameter_history (time TIMESTAMPTZ, parameter_id FK, value, source)  -- 55+ entries
simulation_results (time TIMESTAMPTZ, run_id, country, metric, value)  -- from Julia runs

-- Evidence system tables (Sprint 29) — DDL: scripts/create_evidence_tables.sql
simulation_runs          -- Layer 4 registry: UUID PK, SHA-256 hash, run_type, git_commit, JSONB config
simulation_engine_state  -- Layer 1: TimescaleDB hypertable, full agent state per quarter per run
simulation_events        -- Layer 1: stress triggers, regime changes, swap line activations
simulation_analysis      -- Layer 2: JSONB time series + final state, SFC summary
simulation_distributions -- Layer 2: Monte Carlo distribution data per metric per run
simulation_provenance    -- Layer 2: calibration chain (parameter → method → data source)
simulation_benchmarks    -- Layer 2: GUHMM vs DSGE/VAR/observed per metric per run
```

### Access Rules
- ALWAYS use parameterized queries — NEVER string interpolation
- Use `postgres` MCP for queries in Claude sessions
- Connection via env var `DATABASE_URL` or `GUHMM_DB_*` vars
- TimescaleDB extension must be created with autocommit ON, then tables in transaction

---

## Neo4j 2026.02.2

**Connection:** localhost:7687 (bolt protocol)
**Database:** guhmm

### Graph Model
- **Nodes:** Institution entities with properties (tier, type, jurisdiction, is_gsib, gsib_bucket, lei, bic)
- **Edges:** Typed directed relationships (SUPERVISES, PROVIDES_SWAP_LINE_TO, IS_PRIMARY_DEALER_FOR, CLEARS_DERIVATIVES_THROUGH, etc.)
- **GDS projections:** centrality analysis, community detection, shortest path, contagion simulation

### Key Cypher Patterns
```cypher
-- Find all primary dealers for a sovereign market
MATCH (bank:Institution)-[:IS_PRIMARY_DEALER_FOR]->(market:Institution)
WHERE market.jurisdiction = $jurisdiction
RETURN bank.acronym, bank.gsib_bucket

-- Contagion path from failing institution
MATCH path = shortestPath((source:Institution)-[*..5]->(target:Institution))
WHERE source.acronym = $source_acronym
RETURN path
```

### Access Rules
- Use `neo4j-mcp` for Cypher queries in Claude sessions
- ALWAYS use parameters ($variable) — never concatenate strings
- Load data from PostgreSQL -> Neo4j (not the reverse — PG is source of truth)

---

## Infrastructure Services

| Service | Host | Port | Purpose |
|---------|------|------|---------|
| PostgreSQL 17 | localhost | 5432 | Relational store + TimescaleDB |
| Neo4j 2026.02.2 | localhost | 7687 (bolt), 7474 (browser) | Graph analytics |
| Docker Desktop | WSL2 backend | — | Container orchestration |

## QuantLib (Phase B)

- IRS pricing: par swap rate calculation, PV01, DV01
- CDS pricing: survival probability, hazard rate, upfront/running spread
- Called from Julia via `PyCall.jl` or direct C++ binding
- Used by SwapMarket agent (Sprint 24) for mark-to-market

## Calibration Tools (Sprint 30 — IMPLEMENTED)

### Black-it Calibration Engine
- **Package:** `src/guhmm/calibration/blackit_wrapper.py` — `GUHMMCalibrator` class
- **Theory:** Bank of Italy's Black-it library for Bayesian ABM calibration
- **Architecture:** `GUHMMCalibrator` wraps Black-it with GUHMM-specific loss functions
- **Loss functions:** `loss_functions.py` — moment matching (mean/std/skew/kurtosis), growth rate distribution, trajectory RMSE, composite multi-series
- **Parameter space:** `parameter_space.py` — `CalibrationBounds` dataclass with Black-it format conversion
- **Fallback:** Random search when Black-it not installed (development/CI)
- **Inner loop:** juliacall bridge (`julia_bridge.py`) for in-process Julia execution

### SALib Sobol Sensitivity Analysis
- **Package:** `src/guhmm/calibration/sobol_analysis.py`
- **Two-stage strategy:**
  1. Morris screening on all parameters (~200 evaluations) -> identify top-N by mu_star
  2. Sobol on top-N (~10K evaluations) -> first-order (S1) and total-order (ST) indices
- **Parameter registry:** `param_registry.py` — 22 parameters (expanded Sprint 36) with bounds, groups, defaults, units. Groups: macro, reflexivity, international, banking, real_estate, production
- **SALib problem:** Automatic generation from registry for both Morris and Sobol

### Julia-Python Bridge
- **Package:** `src/guhmm/calibration/julia_bridge.py` — `JuliaBridge` class
- **Method:** juliacall (in-process Julia execution) — chosen over subprocess (too slow) and FastAPI (unnecessary network hop)
- **Lazy init:** Julia started only when first needed, LOAD_PATH configured, `using GUHMM`
- **Interface:** `run_simulation(params)` -> dict with GDP, credit, CET1, bond yield, etc.

### Macro Data Pipeline (IMPLEMENTED)
- **Package:** `src/guhmm/macro/`
- **Common interface:** `BaseFetcher.fetch_series(series_id, start, end) -> MacroSeries`
- **Models:** Pydantic (`MacroSeries`, `SeriesMetadata`, `FetchResult`) with vintage date tracking
- **Orchestrator:** `MacroPipeline` — fetch, validate, store to PostgreSQL (parameterized queries)
- **SQL schema:** `scripts/create_macro_tables.sql` — `macro_series` + `regime_classifications`

| Source | Fetcher | Python Package | Key Series |
|--------|---------|---------------|------------|
| FRED (Federal Reserve) | `fred_fetcher.py` | `fredapi` | GDPC1, FEDFUNDS, DGS10, CPIAUCSL, CSUSHPINSA, UNRATE + 5 more |
| BIS Statistics | `bis_fetcher.py` | `sdmx1` / REST | Credit-to-GDP gaps, property prices, DSR, credit/GDP |
| ECB SDW | `ecb_fetcher.py` | `sdmx1` / REST | MRO rate, EONIA, HICP, M3, private credit |
| IMF IFS | `imf_fetcher.py` | `requests` / REST | GDP, CPI, debt/GDP, current account |
| Yahoo Finance | `yahoo_fetcher.py` | `yfinance` | VIX, S&P 500, EUR/USD, GBP/USD, crude oil, gold, BTC |

### Regime Classifier (IMPLEMENTED)
- **Package:** `src/guhmm/calibration/regime_classifier.py`
- **Method:** Deterministic threshold-based (auditable for publication, no ML black box)
- **Dimensions:** GDP growth (contraction/low/high) x inflation (deflation/low/high) x credit (deleveraging/moderate/boom)
- **States:** 27 composite regimes (3^3), each with descriptive label and `is_crisis` property
- **Interface:** `classify_regime(gdp, inflation, credit)` -> `RegimeClassification`
- **Sequence analysis:** `classify_sequence()` for time series with transition detection

### FastAPI Backend (72 Endpoints — Sprint 30 foundation + Sprint 31 Layer 2 + Sprint 32 ontology + Sprint 33 network + Sprint 34 risk/exports/simulation + Sprint 35 commercial/scenario + Sprint 36 scenario pipeline + Sprint 37 validation/compute + Sprint 38 monitoring)
- **Package:** `src/guhmm/api/`
- **App:** `main.py` — FastAPI with CORS (localhost:3000, localhost:5173), GET + POST
- **Sprint 30 Endpoints (5):**
  - `GET /api/v1/health` — status, version, sprint
  - `GET /api/v1/runs` — Layer 4 registry (paginated, filterable by run_type)
  - `GET /api/v1/runs/{run_id}` — Run detail
  - `GET /api/v1/runs/{run_id}/analysis` — Layer 2 analysis data
  - `GET /api/v1/runs/{run_id}/srm` — Full SRM export
- **Sprint 31 Endpoints (10):**
  - `GET /api/v1/runs/{run_id}/benchmarks` — GUHMM vs DSGE/VAR/observed (filterable by metric)
  - `GET /api/v1/runs/{run_id}/distributions` — Monte Carlo CIs (filterable by scenario)
  - `GET /api/v1/runs/{run_id}/provenance` — Calibration source chain
  - `GET /api/v1/runs/{run_id}/events` — Stress triggers, regime changes (filterable by type, quarter)
  - `GET /api/v1/macro/sources` — 5 fetcher catalogs, 31 series total
  - `GET /api/v1/macro/series` — Stored macro time series query (date/country filters)
  - `GET /api/v1/calibration/thresholds` — Default regime thresholds
  - `POST /api/v1/calibration/classify` — Single-quarter 27-state regime classification
  - `POST /api/v1/calibration/classify-sequence` — Multi-quarter regime sequence
  - `GET /api/v1/evidence/academic-view/{run_id}` — Layer 3a publishable view (ODD/TRACE/FAIR, variable renaming, 4 sig fig)
- **Sprint 32 Endpoints (8):**
  - `GET /api/v1/ontology/summary` — Aggregate counts (institutions, params, rels, legal bases, G-SIBs, breakdowns)
  - `GET /api/v1/ontology/institutions` — Paginated, filterable (tier, jurisdiction, type, gsib, search ILIKE)
  - `GET /api/v1/ontology/institutions/{id}` — Institution detail (LEI, BIC, notes)
  - `GET /api/v1/ontology/parameters` — Paginated, filterable (parameter_type, jurisdiction), JOIN legal_bases
  - `GET /api/v1/ontology/parameters/{id}` — Parameter detail with legal basis provenance
  - `GET /api/v1/ontology/relationships` — Paginated, filterable (relationship_type), JOIN institutions for names
  - `GET /api/v1/ontology/legal-bases` — Paginated, filterable (jurisdiction, document_type)
  - `GET /api/v1/ontology/legal-bases/{id}` — Legal basis detail with linked parameters
- **Sprint 33 Endpoints (5):**
  - `GET /api/v1/network/graph` — Full graph with tier/jurisdiction/type/relationship_type filters + optional centrality enrichment
  - `GET /api/v1/network/centrality` — PageRank (Page et al. 1999) + Betweenness (Brandes 2001) + Degree (algorithm param: all/pagerank/betweenness/degree)
  - `GET /api/v1/network/communities` — Label propagation community detection (20 rounds, Louvain fallback)
  - `GET /api/v1/network/contagion-path` — BFS shortest paths between institutions (source, target, k params)
  - `GET /api/v1/network/node/{node_id}/neighborhood` — Ego network (1-3 hops depth)
- **Sprint 34 Endpoints (14):**
  - `GET /api/v1/risk/options/price` — Black-Scholes option pricing (spot, strike, T, r, σ, type)
  - `GET /api/v1/risk/options/greeks` — Option Greeks (delta, gamma, vega, theta, rho)
  - `GET /api/v1/risk/var/{run_id}` — VaR from simulation run (historical, parametric, stress)
  - `GET /api/v1/risk/systemic` — Full systemic risk report (SRISK + CoVaR + MES for 29 G-SIBs)
  - `GET /api/v1/risk/systemic/{institution_id}` — Single institution systemic risk detail
  - `GET /api/v1/export/eba/{run_id}` — EBA EU-wide stress test export
  - `GET /api/v1/export/eba/{run_id}/download` — EBA CSV download
  - `GET /api/v1/export/dfast/{run_id}` — Fed DFAST/CCAR export (14-quarter horizon)
  - `GET /api/v1/export/fsb/{run_id}` — FSB systemic risk indicators export
  - `GET /api/v1/export/government/{run_id}` — Layer 3c government view (OFFICIAL classification)
  - `GET /api/v1/export/open-data/{run_id}` — Open data format catalog (CSV/Parquet/Arrow/OWL)
  - `GET /api/v1/simulation/parameters` — 10 tunable simulation parameters with bounds
  - `GET /api/v1/simulation/presets` — 9 scenario presets (baseline + 8 counterfactuals)
  - `POST /api/v1/simulation/counterfactual` — Run counterfactual analysis with parameter overrides
- **Sprint 35 Endpoints (6):**
  - `GET /api/v1/commercial/view/{run_id}` — Watermarked + perturbed Layer 3b (requires X-Client-Id)
  - `GET /api/v1/commercial/epsilon-budget` — Client privacy budget status
  - `POST /api/v1/commercial/scenario` — Rate-limited custom scenario (10/hr cap)
  - `POST /api/v1/simulation/scenarios/save` — Persist named scenario
  - `GET /api/v1/simulation/scenarios` — List saved scenarios
  - `POST /api/v1/simulation/scenarios/compare` — Multi-scenario comparison
- **Sprint 36 Endpoints (8):**
  - `GET /api/v1/scenarios` — Scenario library listing (severity/region filters)
  - `GET /api/v1/scenarios/{scenario_id}` — Full scenario detail (MUST be last route — catch-all)
  - `POST /api/v1/scenarios/run` — Execute 7-stage pipeline (sync)
  - `GET /api/v1/scenarios/jobs` — List all pipeline jobs
  - `GET /api/v1/scenarios/jobs/{job_id}/status` — Job status
  - `GET /api/v1/scenarios/jobs/{job_id}/results` — Full results with stages + validation verdicts
  - `GET /api/v1/scenarios/jobs/{job_id}/trajectories` — Percentile bands per metric (p5/p25/p50/p75/p95)
  - `GET /api/v1/scenarios/jobs/{job_id}/distributions` — Distribution summary (metric/quarter filters)
  - `GET /api/v1/scenarios/calibration/parameters` — 22-parameter registry with bounds
- **Sprint 37 Endpoints (6):**
  - `POST /api/v1/validation/campaign` — Start full validation campaign (sync, returns campaign_id)
  - `GET /api/v1/validation/campaign/status` — Campaign progress (N of 23 complete, per-crisis results)
  - `GET /api/v1/validation/matrix` — N×N cross-validation accuracy matrix
  - `GET /api/v1/validation/batting-average` — Aggregate accuracy: batting average, AUROC, CRPS, Wilson CI
  - `GET /api/v1/validation/benchmark-comparison` — GUHMM vs RW vs AR(1) vs mean per crisis
  - `GET /api/v1/compute/status` — Compute environment: CPU threads, GPU available, throughput
- **Sprint 38 Endpoints (10):**
  - `GET /api/v1/monitoring/state` — All 20 countries current monitoring state
  - `GET /api/v1/monitoring/state/{country_code}` — Single country deep dive
  - `GET /api/v1/monitoring/traffic-lights` — Traffic light grid (20 x 6)
  - `GET /api/v1/monitoring/traffic-lights/{country_code}` — Country traffic light detail
  - `GET /api/v1/monitoring/alerts` — Filterable alert feed (country, level, limit)
  - `GET /api/v1/monitoring/forward/{country_code}` — Forward projection percentile bands
  - `GET /api/v1/monitoring/pattern-match/{country_code}` — Historical DTW pattern matches
  - `GET /api/v1/monitoring/ingestion/status` — Per-source fetch status
  - `POST /api/v1/monitoring/ingestion/trigger` — Manual fetch trigger
  - `GET /api/v1/monitoring/stream` — SSE real-time push (configurable interval, max_events)
- **DB:** Parameterized psycopg2 queries with in-memory fallback when DB unavailable. Network endpoints use in-memory graph cache from ontology data modules (Neo4j GDS prepared but graph not yet populated).
- **Input validation:** Regex whitelists on all string filters, UUID validation, bounded pagination
- **Sprint 39 Endpoints (8):**
  - `GET /api/v1/ml/surrogate/status` — Surrogate model status + metrics (R², RMSE, inference time)
  - `POST /api/v1/ml/surrogate/predict` — Fast scenario prediction (< 10ms, RESTRICTED 10/hr)
  - `GET /api/v1/ml/early-warning/{country_code}` — Crisis probability at 4 horizons (4Q/8Q/12Q/20Q)
  - `GET /api/v1/ml/early-warning/overview` — All 20 countries crisis probabilities + AUROC + feature importance
  - `GET /api/v1/ml/regime/transitions` — Regime transition matrix + crisis entry probability + most likely path
  - `GET /api/v1/ml/opportunities` — Current model-vs-market divergences with conviction scores
  - `GET /api/v1/ml/signals` — Active trade signals with half-Kelly sizing
  - `GET /api/v1/ml/backtest` — Backtest results (DSR, PBO, Calmar, equity curve)
- **DB:** Parameterized psycopg2 queries with in-memory fallback when DB unavailable. Network endpoints use in-memory graph cache from ontology data modules (Neo4j GDS prepared but graph not yet populated).
- **Input validation:** Regex whitelists on all string filters, UUID validation, bounded pagination
- **Sprint 40 Endpoints (6):**
  - `GET /api/v1/accuracy/report` — Full accuracy report (AUROC 4Q/8Q, DeLong, per-crisis, channel ablation, Forbes-Rigobon, model evolution, verdicts)
  - `GET /api/v1/accuracy/per-crisis` — Per-crisis accuracy (23 episodes: predicted prob, actual, RMSE, CRPS, verdict)
  - `GET /api/v1/accuracy/auroc-comparison` — AUROC comparison: GUHMM vs BIS credit gap vs ECB d-SRI vs baselines (4+ models)
  - `GET /api/v1/accuracy/channel-decomposition` — Channel ablation study (4 channels: financial, trade, portfolio, FX — delta AUROC + significance)
  - `GET /api/v1/accuracy/model-evolution` — Sprint-by-sprint AUROC evolution (model improvement trajectory)
  - `GET /api/v1/accuracy/contagion-diagnostics` — Forbes-Rigobon pairs, global cycle PC1 variance, hierarchy tax EMBI+ correlation
- **Sprint 42 Endpoints (3):**
  - `GET /api/v1/calibration/crisis` — List all crisis calibration runs (DB or in-memory fallback)
  - `GET /api/v1/calibration/crisis/{crisis_id}/latest` — Latest calibration result for one episode
  - `POST /api/v1/calibration/crisis/{crisis_id}` — Run Black-it calibration via Julia bridge
- **Models:** ~117 Pydantic response schemas (18 from Sprint 30-31 + 12 ontology + 12 network + 15 risk/export/simulation + 4 commercial/scenario + 11 scenario pipeline + 7 Sprint 37 + ~11 Sprint 38 monitoring + ~12 Sprint 39 ML + ~12 Sprint 40 accuracy + ~3 Sprint 42 crisis calibration)

### React Frontend (Sprint 32-40 — IMPLEMENTED)
- **Package:** `frontend/` — Vite + React 19 + TypeScript (strict mode)
- **Build:** `pnpm build` — zero TS errors, production bundle ~983KB
- **State management:** TanStack Query v5 (server state caching, loading states, error handling)
- **Styling:** Tailwind CSS v4 (CSS-first config, dark theme)
- **Charts:** Recharts 3.x (BarChart for tier distribution, LineChart for time series, equity curves)
- **Graph visualization:** Sigma.js v3 (WebGL) + graphology + @react-sigma/core (Sprint 33)
- **Routing:** React Router v7 (22 routes, nested under RootLayout with sidebar) [unchanged Sprint 40 — /accuracy page enhanced in place]
- **Icons:** Lucide React (tree-shakeable)
- **UI primitives:** Card, Badge, Skeleton, Input, Select, Table (lightweight, no runtime dependency)
- **Dev proxy:** Vite proxy `/api` → `http://localhost:8000` (eliminates CORS in dev)
- **Files:** 59 source files (~6,400 lines)
- **Routes:**
  - `/` — Dashboard (health, ontology summary, tier chart, recent runs)
  - `/runs` — Run Browser (paginated table, run_type filter)
  - `/runs/:runId` — Run Detail (metadata, SFC verification, time series chart, events, benchmarks)
  - `/ontology` — Ontology Explorer (institution table with 5 filters, tier chart, search, pagination)
  - `/ontology/institutions/:id` — Institution Detail (LEI, BIC, G-SIB bucket)
  - `/ontology/parameters` — Parameters (table with type/jurisdiction filters, pagination)
  - `/ontology/parameters/:id` — Parameter Detail (value, legal basis provenance with source link)
  - `/legal` — Legal Browser (table with jurisdiction/document_type filters)
  - `/legal/:id` — Legal Detail (linked parameters table)
  - `/network` — Network Visualizer (Sigma.js WebGL graph, interactive hover/click, contagion path analysis)
  - `/risk` — Risk Dashboard (SRISK bar chart, CoVaR/MES tables, system VaR summary)
  - `/simulation` — Simulation Lab (parameter sliders, scenario presets, counterfactual comparison)
  - `/scenarios` — Scenario Runner (23 crisis cards, severity filter, run pipeline)
  - `/scenarios/:jobId` — Scenario Results (pipeline stages, verdicts, trajectory AreaChart p5-p95)
  - `/validation` — Validation Dashboard (batting average, benchmark comparison, cross-validation heatmap)
  - `/accuracy` — Historical Accuracy (AUROC comparison, statistical significance, region breakdown)
  - `/monitoring` — Live Dashboard (summary cards, traffic light grid 20x6, alert feed, ingestion status)
  - `/monitoring/:countryCode` — Country Detail (regime cards, EWS gauges, forward projection AreaChart, pattern matches)
  - `/early-warning-ml` — Crisis Warning (ML crisis probability table, feature importance, regime transitions, model comparison)
  - `/opportunities` — Opportunities & Signals (model-vs-market divergences, Kelly-sized trade signals, backtest equity curve)
- **Sprint 33 Graph Dependencies:** sigma 3.0.2, graphology 0.26.0, @react-sigma/core 5.0.6, @react-sigma/layout-forceatlas2 5.0.6, @react-sigma/layout-circular 5.0.6, graphology-layout 0.6.1, graphology-layout-forceatlas2 0.10.1, graphology-metrics 2.4.0, graphology-communities-louvain 2.0.2, graphology-shortest-path 2.1.0
- **Sprint 33 Frontend Files (10 new, ~1,256 lines):** pages/network.tsx, components/network/graph-container.tsx, graph-events.tsx, graph-controls.tsx, node-detail-panel.tsx, contagion-path.tsx, graph-legend.tsx, hooks/use-network.ts, lib/graph-utils.ts + modified lib/api.ts
- **Sprint 34 Frontend Files (10 new, ~890 lines):** pages/risk-dashboard.tsx, pages/simulation-lab.tsx, hooks/use-risk.ts, hooks/use-simulation-lab.ts + modified lib/api.ts, App.tsx, nav-sidebar.tsx
- **Sprint 35 Frontend Files (3 modified):** hooks/use-simulation-lab.ts (+2 hooks: useSavedScenarios, useSaveScenario), lib/api.ts (+2 types, +2 fetch functions), pages/simulation-lab.tsx (reflexivity section label)
- **Sprint 36 Frontend Files (3 new, 3 modified, ~550 lines):** pages/scenarios.tsx, pages/scenario-results.tsx, hooks/use-scenarios.ts + modified lib/api.ts, App.tsx, nav-sidebar.tsx
- **Sprint 37 Frontend Files (3 new, 3 modified, ~450 lines):** pages/validation-dashboard.tsx (batting average, benchmark comparison table, cross-validation heatmap), pages/historical-accuracy.tsx (AUROC comparison, statistical significance, region breakdown), hooks/use-validation.ts (6 hooks: useCampaignStatus, useCrossValidationMatrix, useBattingAverage, useBenchmarkComparison, useComputeStatus, useStartCampaign) + modified lib/api.ts (+7 types, +6 fetch functions), App.tsx (+2 routes), nav-sidebar.tsx (+2 links)
- **Sprint 38 Frontend Files (3 new, 3 modified, ~500 lines):** pages/live-dashboard.tsx (summary cards, traffic light grid, alert feed, ingestion panel), pages/country-detail.tsx (regime cards, EWS gauges, forward projection AreaChart, pattern match cards), hooks/use-monitoring.ts (8 TanStack Query hooks + 1 SSE EventSource hook) + modified lib/api.ts (+120 lines: 12 interfaces, 9 fetch functions), App.tsx (+2 routes), nav-sidebar.tsx (+1 link: Activity icon)
- **Sprint 39 Frontend Files (3 new, 3 modified, ~800 lines):** pages/early-warning-ml.tsx (layperson-friendly: summary cards with AUROC/risk counts, crisis probability table 20×4 horizons with green/amber/red, feature importance bar chart with plain-language explainers, regime transition card, model comparison table RF/GBM/logistic), pages/opportunities.tsx (layperson-friendly: active signals/confidence/backtest score/overfitting cards, Kelly Criterion explainer, opportunities table with per-column tooltips, sized signals table, equity curve LineChart, backtest metrics with plain-language explanations), hooks/use-ml.ts (7 TanStack Query hooks: useSurrogateStatus, useEarlyWarningOverview, useEarlyWarningCountry, useRegimeTransitions, useOpportunities, useTradeSignals, useBacktestResults) + modified lib/api.ts (+150 lines: 12 ML interfaces, 7 fetch functions), App.tsx (+2 routes), nav-sidebar.tsx (+2 links: BrainCircuit + TrendingUp icons)

### Formal Validation Exercises (IMPLEMENTED)
- **Package:** `engine/src/evidence/validation.jl` — `ValidationMod`
- **VAL-009:** `run_val_009()` — Granger causality (Pillar 5), swap→bond p < 0.05 CONFIRMED
- **VAL-006:** `run_val_006()` — Minsky cycle (boom-bust HPI detection via `detect_minsky_cycle()`)
- **VAL-010:** `run_val_010()` — 2005-2008 GFC backtest (GDP decline, HPI bust, credit contraction)
- **SRM integration:** Each VAL populates `statistical_tests` and `acceptance_criteria` in SRM results
- **RFC 3161:** `request_rfc3161_timestamp()` in serialization.jl — FreeTSA.org, graceful fallback

---

## Zero-Cost Competitive Modules (Phase C-D, Sprints 31-39)

All modules below use Julia stdlib + existing dependencies. No new paid infrastructure. Three-zone safety architecture ensures SFC integrity — see `docs/claude/sprint-roadmap.md`.

### Zone 1: Pre-Processing (Feeds INTO Engine)
- **Macro data pipeline** (Sprint 30-31): FRED/BIS/ECB/IMF fetchers → PostgreSQL staging → calibration input
- **Regime classifier** (Sprint 30): Growth × inflation × credit state → parameter regime selection
- **Ontology expansion** (Sprint 35): ~767 → ~1,200 institutions from FSB/SEC/CCP public data

### Zone 2: Simulation Loop (OFF-SFC Only)
- **Reflexivity feedback** (Sprint 35): Market sentiment signal (Soros 1987 formalization). Same OFF-SFC pattern as SwapMarket/RepoMarket. Agents read sentiment, no balance sheet changes. novel contribution. IMPLEMENTED.

### Zone 3: Post-Processing (Reads FROM Engine Output)
- **Options pricer** (Sprint 34): Black-Scholes + Greeks in Julia (~146 lines). Prices puts/calls on GUHMM scenario predictions. Uses `LinearAlgebra` + `Distributions` (existing deps). IMPLEMENTED.
- **Portfolio VaR engine** (Sprint 34): Historical simulation VaR, parametric VaR, component VaR, stress VaR (~183 lines Julia). Uses `LinearAlgebra` + `Distributions` + `Statistics` (existing deps). IMPLEMENTED.
- **Risk parity optimizer** (Sprint 34): Equal risk contribution via cyclical coordinate descent (~101 lines Julia). Uses `LinearAlgebra` (stdlib). IMPLEMENTED.
- **Black-Litterman optimizer** (Sprint 35): Bayesian portfolio optimization from GUHMM scenario views (~145 lines Julia). Uses `LinearAlgebra` (stdlib). IMPLEMENTED.
- **Regulatory exporters** (Sprint 34): EBA stress test, DFAST/CCAR, FSB systemic risk (SRISK, CoVaR, MES) — published formulas applied to GUHMM Layer 2 data. IMPLEMENTED.
- **ML Meta-Layer** (Sprint 39): All Zone 3 post-processing — reads FROM engine output, zero SFC risk. IMPLEMENTED.
  - **Corpus builder** (`src/guhmm/ml/corpus.py`): Synthetic training data, 11 parameter ranges × 15 metrics. Parquet-ready. Falls back gracefully without Julia bridge.
  - **Neural surrogate** (`src/guhmm/ml/surrogate.py`): MLP for millisecond inference (Lamperti et al. 2018). Primary: sklearn MLPRegressor. Fallback: numpy linear regression. Target R² > 0.95.
  - **Early warning classifier** (`src/guhmm/ml/early_warning_classifier.py`): RF primary (Holopainen & Sarlin 2017), GBM secondary, logistic baseline mandatory (Beutel et al. 2019). Multi-horizon AUROC (4Q/8Q/12Q/20Q). 14 features. sklearn only.
  - **Regime predictor** (`src/guhmm/ml/regime_predictor.py`): Empirical transition matrix (Hamilton 1989) with Laplace smoothing. Crisis entry probability, most likely path. Pure numpy — no ML deps.
  - **Opportunity identifier** (`src/guhmm/ml/opportunity.py`): Model-vs-market divergence scanner. 10 countries × 3 asset classes. Plain-language rationale generation.
  - **Signal generator** (`src/guhmm/ml/signal_generator.py`): Half-Kelly default (Thorp 2006). Multi-asset via Σ⁻¹μ. Position size caps (10%).
  - **Backtester** (`src/guhmm/ml/backtester.py`): Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014). PBO via CSCV (Bailey et al. 2014). Calmar ratio, equity curve.
