# GUHMM V2 — Sprint Roadmap

## Sprint History

| Sprint | Phase | Status | Closed | Summary |
|--------|-------|--------|--------|---------|
| 0-13 | V1 | COMPLETE | — | Full Python ontology (420 inst, 113 params, 774 rels) + AB-SFC simulation (8 agents, Keen ODE, Monte Carlo, multi-country, hierarchy tax). 25/25 e2e tests, 68 Python files, 21,423 LOC. |
| 14 | Phase 0 | COMPLETE | — | PostgreSQL + Neo4j migration from SQLite. TimescaleDB for time series. 35 PASS, 0 FAIL. |
| 15 | Phase 0 | COMPLETE | — | Julia engine bootstrap. 16 Julia files, 2,065 lines. 3 bugs fixed (export ambiguity, ODE bounds, wall clock). 30/30 tests. |
| 16 | Phase A | COMPLETE | 2026-03-31 | OTC derivatives ontology. 454 inst (+34), 157 params (+44), 898 rels (+124). Pillar 5 ontological foundation. 84/84 tests. |
| 17 | Phase A | COMPLETE | 2026-03-31 | NBFI Deep Build. 533 inst (+79), 175 params (+18), 1,202 rels (+304). Tiers 12-13. 108/108 tests. |
| 18 | Phase A | COMPLETE | 2026-03-31 | Real Estate + FX. 597 inst (+64), 190 params (+15), 1,477 rels (+275). Tiers 14-15. 134/134 tests. |
| 19 | Phase A | COMPLETE | 2026-03-31 | Production Network ontology. 737 inst (+140), 215 params (+25), 1,785 rels (+308). Tier 16. 158/158 tests. |
| 20 | Phase A | COMPLETE | 2026-03-31 | Climate + Geopolitical. 767 inst (+30), 235 params (+20), 1,840 rels (+55). Tier 17. 186/186 tests. |
| 21 | Phase A | COMPLETE | 2026-04-01 | QA + FIBO Alignment (Phase A finale). 120 legal bases, 0 citation warnings, OWL export (15,988 triples). 268/268 tests. |
| 22 | Phase B | COMPLETE | 2026-03-31 | SFC Accounting Rewrite (Phase B begins). 12 Julia files (1,256 lines). All changes via ledger functions. 30/30 tests (282 assertions). |
| 23 | Phase B | COMPLETE | 2026-04-01 | Heterogeneous Core Agents. 29 G-SIBs, 4 FSB buckets, 7 jurisdictions. BankingSystem wrapper. 38/38 tests (317 assertions). |
| 24 | Phase B | COMPLETE | 2026-04-01 | DealerAgent + SwapMarket. Pillar 5 Granger causality CONFIRMED p < 0.05. 48/48 tests (388 assertions). |
| 25 | Phase B | COMPLETE | 2026-04-01 | HedgeFund + MMF. Dash-for-cash cascade. 60/60 tests (475 assertions). |
| 26 | Phase B | COMPLETE | 2026-04-02 | RealEstateAgent. Kiyotaki-Moore HPI, CD-6 Minsky Cycle confirmed. 72/72 tests (569 assertions). |
| 27 | Phase B | COMPLETE | 2026-04-02 | FX + Energy. Dornbusch/Fama/Rogoff exchange rates, 2022 energy crisis test. 84/84 tests (640 assertions). |
| 28 | Phase B | COMPLETE | 2026-04-02 | Production Network simulation. 20-sector Leontief IO, CD-7 COVID K-shaped recovery. 96/96 tests (850 assertions). |
| 29 | Phase B | COMPLETE | 2026-04-02 | Evidence System + Multi-Country. 4-layer evidence system (ODD/TRACE/FAIR/GLP), SRM JSON + SHA-256, 20 countries (C6/G20/FC/EM), repo market (Gorton & Metrick 2012). 7 PostgreSQL tables. 120/120 tests (1043 assertions). |
| 30 | Phase B | COMPLETE | 2026-04-03 | Calibration + First Formal Validations (Phase B finale). Black-it + SALib Sobol calibration engine, 3 formal VAL exercises (VAL-009 Granger p<0.05, VAL-006 Minsky boom-bust, VAL-010 GFC backtest). RFC 3161 timestamps. FastAPI foundation. Macro pipeline (5 fetchers). Regime classifier (27 states). Ghosh supply-push. DTI tuning. LibPQ stubs. 146/146 Julia tests (1177 assertions) + 350 Python tests. |
| 31 | Phase C | COMPLETE | 2026-04-03 | FastAPI Backend + Macro Integration (Phase C begins). Full Layer 2 API (15 endpoints). Academic view (3a) with ODD/TRACE/FAIR filtering. Benchmarks, distributions, provenance, events. Macro API (5 sources, 31 series). Regime classifier API (POST classify + sequence). 0 bugs. 380 Python tests (+30) + 146/146 Julia (1177 assertions). |
| 32 | Phase C | COMPLETE | 2026-04-04 | Ontology Explorer + Run Browser (first frontend sprint). 8 new ontology API endpoints (summary, institutions list/detail, parameters list/detail, relationships, legal-bases list/detail). React + TS + Vite frontend (26 files, ~2,200 lines). 9 routes: Dashboard, Run Browser, Run Detail, Ontology Explorer, Institution Detail, Parameters, Parameter Detail, Legal Browser, Legal Detail. TanStack Query v5 + Recharts + Tailwind v4. 23 total API endpoints. 0 bugs. 416 Python tests (+36) + 146/146 Julia (1177 assertions). |
| 33 | Phase C | COMPLETE | 2026-04-04 | Network Visualizer (Sigma.js + Neo4j). 5 network API endpoints (graph, centrality, communities, contagion-path, neighborhood). Sigma.js v3 WebGL + graphology + @react-sigma/core. Interactive: hover highlighting (reducer pattern), node click sidebar, contagion path analysis (BFS). PageRank (Page et al. 1999), betweenness (Brandes 2001), label propagation. Controls: color-by, size-by, layout toggle, filters. 10 new frontend files (~1,256 lines), 34 total files, 10 routes. 28 total API endpoints. 0 bugs. 466 Python tests (+50) + 146/146 Julia (1177 assertions). |
| 34 | Phase C | COMPLETE | 2026-04-04 | Simulation Lab + Risk Analytics + Regulatory Exporters. 3 Julia risk modules: options pricer (Black-Scholes + Greeks, Abramowitz & Stegun CDF), VaR engine (historical, parametric, stress, component VaR — Acklam quantile), risk parity (Maillard, Roncalli & Teïletche 2010). FSB systemic risk: SRISK (Brownlees & Engle 2017), CoVaR (Adrian & Brunnermeier 2016), MES (Acharya et al. 2017) for 29 G-SIBs. Regulatory exporters: EBA stress test CSV, DFAST/CCAR (14-quarter horizon), FSB systemic. Layer 3c government view (SHA-256 integrity, policy variable mapping, Lucas Critique). Simulation lab: 8 parameter sliders, 7 scenario presets (baseline + 6 counterfactuals), POST counterfactual API. React frontend: Risk Dashboard (/risk) with SRISK bar chart + CoVaR/MES tables, Simulation Lab (/simulation) with sliders + comparison chart. Zero new Julia deps. 14 new API endpoints (42 total). 12 frontend routes (+2), 44 files (+10). 0 bugs. 510 Python tests (+44) + 162/162 Julia tests (1216 assertions). [Zone 3] |
| 35 | Phase C | COMPLETE | 2026-04-05 | Reflexivity + Optimizer + Commercial Security. Brock-Hommes (1998) adaptive belief system (fundamentalist/chartist switching, intensity-of-choice β, sentiment modulates dealer risk appetite). Black-Litterman (1992) portfolio optimizer. Commercial security (Layer 3b): Laplace mechanism differential privacy, Agrawal-Kiernan watermarking, sliding window rate limiter, structured audit logging. 6 new API endpoints (48 total). 10 sim parameters (+2), 9 scenario presets (+2). 0 bugs. 538 Python tests (+28) + 178/178 Julia tests (1274 assertions). [Zone 2 + Zone 3] |
| 36 | Phase C | COMPLETE | 2026-04-05 | Historical Scenario Pipeline + Trajectory Monte Carlo. 23 historical crises (1973-2023), 7-stage automated pipeline (load/fetch/align/calibrate/simulate/validate/store), 22-parameter calibration registry, frequency alignment (quarterly aggregation + annual interpolation), trajectory percentile bands (p5/p25/p50/p75/p95 across 15 metrics). 8 new API endpoints (56 total). 2 new frontend pages (Scenario Runner + Results). Recharts AreaChart trajectory visualization. 16 new files, 13 modified. 0 bugs. 569 Python tests (+31) + 186/186 Julia tests (1376 assertions). [Zone 1 + Zone 3 + API + Frontend] |
| 37 | Phase D | COMPLETE | 2026-04-06 | CPU-Parallel Monte Carlo + Systematic Validation Campaign. CPU-parallel replications (Threads.@threads). Statistical tests (KS, Welch t, Cohen's d, CRPS, DM). Benchmark models (RW, AR1, mean). Campaign engine (per-crisis, cross-val, LOO, expanding window, batting average, AUROC). 6 new API endpoints (62 total). 2 frontend pages (/validation, /accuracy). 590 Python tests (+21) + 194/194 Julia tests (1407 assertions). [Zone 3 + API + Frontend] |

---

## V2 COMPLETE — All 48 Sprints Closed (2026-04-14)

V2 codebase frozen for publication. V3 begins at Sprint 49.

**Sprint 48 delivered:** Paper rewrite (451→820 lines, 30→62 references), 10-episode calibration table, Phase E mechanism descriptions, calibration journey narrative (Sprint 42: 0% → Sprint 47: 3-70× overshoot), equilibrium stability diagnosis, 5 future work directions.

---

## Phase E: Close Feedback Loops and V2 Paper (Sprints 43-48)

Phase E addresses the 8 structural gaps identified in the post-Sprint 42 honest gap analysis. The core problem: the Keen-Goodwin ODE is isolated from the financial agent layer. The ODE's stable equilibrium absorbs shocks because financial stress never reaches the ODE state variables. Phase E closes all feedback loops, couples the contagion engine, and produces a V2 paper with honest results.

**Foundation documents:** Obsidian `research/phase-e-gap-analysis.md`, `research/top-down-analysis.md`, `research/phase-e-roadmap.md`

| Sprint | Objective | Gaps | Key Deliverables |
|--------|-----------|------|-----------------|
| 43 | Credit-GDP Feedback Loop | 1, 3, 6 | **COMPLETE 2026-04-12.** CoupledKeenParameters, r_eff, lending contraction feedback, FCI. 8 tests (T224-T231). 231 Julia tests (1893 assertions). |
| 44 | Persistent Shocks + Endogenous Amplification | 2 | **COMPLETE 2026-04-12.** ShockProfileMod: configurable multi-quarter stress (Kindleberger 1978), 3 decay functions (exponential/linear/plateau), 5 predefined crisis profiles. Additive :growth channel integration. 7 tests (T232-T238). 238 Julia tests (1970 assertions). |
| 45 | Contagion Engine Operational Coupling | 4 | **COMPLETE 2026-04-12.** Restructured run_multi_country() from pre-computed to live quarterly stepping. Bridge functions (extract_country_state!, apply_contagion_effects!) wire 4-channel engine into simulation loop. Financial MTM → bank CET1, trade demand → GDP, portfolio risk premium → r_eff, FX → exchange rate. Channel ablation + enable_contagion toggle. 8 tests (T239-T246). 246 Julia tests (2163 assertions). |
| 46 | Agent Heterogeneity + Differential Dynamics | 5, 7 | **COMPLETE 2026-04-12.** Strategic lending allocation (Adrian & Shin 2010), bank failure/resolution (Battiston et al. 2012, Cont & Schaanning 2017), differential stress by G-SIB bucket (Acemoglu et al. 2015). 3 bugs fixed. 7 tests (T247-T253). 253 Julia tests (2200 assertions). |
| 47 | Comprehensive Crisis Recalibration | 8 | **COMPLETE 2026-04-13.** Fixed calibration mapping + ran actual Julia simulations for 10 episodes (200 evaluations total). **Honest results: model overpredicts severity 3-70x (mean 19x). COVID closest at 1.6x. Spearman rho=0.10. AUROC 0.775 (not significant).** Root cause: coupled dynamics initial GDP spike (low r_eff → high Keen investment → +65% before stress hits). Fixed: peak-to-trough GDP measurement, SubprocessBridge ShockProfile + pn_sector_shocks support. Future work: dampen initial coupling, continuous credit loss channel. 7 Julia tests (T254-T260) + 3 new SubprocessBridge tests. 821 Python tests (+24) + 260/260 Julia tests (2222 assertions). |
| 48 | V2 Paper + Publication | — | **COMPLETE 2026-04-14.** Full paper rewrite: 451→820 lines, 30→62 references. 10-episode calibration table with Phase E results (3-70× overprediction). ODD protocol with Keen ODE equations. Calibration journey narrative. Equilibrium stability diagnosis (Grasselli 2012). 5 future work directions. No new tests. V2 codebase frozen. 821 Python + 260/260 Julia tests (2222 assertions). |

**V3 begins Sprint 49.** See Obsidian `research/phase-f-v3-roadmap.md` for comprehensive plan.

---

## Phase F: V3 — Live Ontology + Consolidation Hypothesis (Sprints 49-60+)

V3 transforms GUHMM from a research model into a live institutional intelligence platform. Core thesis: banking consolidation is a one-way ratchet — crises consolidate, recoveries never deconsolidate.

| Sprint | Objective | Key Deliverables |
|--------|-----------|-----------------|
| 49 | V3 Bootstrap + Architecture | V3 repo setup, V2 engine fork, new directory structure, V3 CLAUDE.md |
| 50 | Live Ontology — FFIEC Fetcher | FFIEC bulk data fetcher, 19 G-SIB initial conditions from real Call Reports |
| 51 | Live Ontology — EBA + Cross-Source Validation | EBA transparency fetcher, FFIEC-EBA cross-source validation, 118 tests |
| 52 | Live Ontology — DFAST + BIS CBS + IMF FSI | 3 new fetchers (DFAST, BIS CBS, IMF FSI), persistence layer, multi-source validation, 77 tests |
| 53 | Real Initial Conditions — JSON→Julia Bridge | Python→JSON→Julia bridge, data-driven BankingSystem, 2284 Julia + 230 Python tests |
| 54 | Consolidation Metrics | **COMPLETE 2026-04-17.** ConcentrationMod (HHI, CR-k, Theil entropy + decomposition), directed acquisition (FDIC 2008-2013 pattern), TBTF subsidy proxy (Noss & Sowerbutts 2012), taxpayer transfer accounting, consolidation ratchet index (novel contribution). Acquisition eligibility: CET1 > 7%, selection by max(CET1 × assets). 16 academic papers. Zone 3 post-processing. 15 Julia tests (T276-T290) + 40 Python tests. 2333 Julia assertions + 235 Python tests. 0 bugs. [Zone 3 + Engine] |

**Current sprint: 54 (complete)**

---

## Phase C: Web Platform + Competitive Capabilities (Sprints 31-36)

All Phase C additions follow the three-zone safety architecture (see Obsidian `research/guhmm-architecture-safety-zones.md`):
- **Zone 1 (Pre-processing):** Feeds INTO engine. Zero risk to SFC.
- **Zone 2 (Simulation loop):** Only reflexivity feedback (Sprint 35, OFF-SFC signal). Safe.
- **Zone 3 (Post-processing):** Reads FROM engine output. Zero risk to SFC.

| Sprint | Objective | Key Deliverables |
|--------|-----------|-----------------|
| 31 | FastAPI Backend + Julia-Python Bridge + Macro Integration | **COMPLETE 2026-04-03.** Full Layer 2 API (15 endpoints). Academic view (3a) with ODD/TRACE/FAIR filtering. Benchmarks, distributions, provenance, events endpoints. Macro pipeline API (5 sources, 31 series). Regime classifier API. 380 Python + 146 Julia tests. [Zone 1 + API] |
| 32 | Ontology Explorer + Run Browser | **COMPLETE 2026-04-04.** 8 ontology API endpoints + React frontend (26 files, 9 routes). TanStack Query + Recharts + Tailwind v4. 23 total endpoints. 416 Python + 146 Julia tests. [API + Frontend] |
| 33 | Network Visualizer (Sigma.js + Neo4j) | **COMPLETE 2026-04-04.** 5 network API endpoints (graph, centrality, communities, contagion-path, neighborhood). Sigma.js WebGL + graphology + @react-sigma/core. Interactive: hover highlighting, node click sidebar, contagion path analysis. PageRank, betweenness, label propagation. 10 new frontend files (~1,256 lines), 10 routes. 28 total endpoints. 466 Python + 146 Julia tests. [API + Frontend + Graph Analytics] |
| 34 | Simulation Lab + Risk Analytics + Regulatory Exporters | **COMPLETE 2026-04-04.** 3 Julia risk modules (options pricer, VaR engine, risk parity). FSB systemic risk (SRISK, CoVaR, MES) for 29 G-SIBs. Regulatory exporters (EBA, DFAST/CCAR, FSB). Layer 3c government view. Simulation lab (8 sliders, 7 presets, POST counterfactual). Risk Dashboard + Simulation Lab frontend pages. 14 new API endpoints (42 total). 12 routes, 44 files. 510 Python + 162 Julia tests. [Zone 3] |
| 35 | Reflexivity + Optimizer + Commercial Security | **COMPLETE 2026-04-05.** Brock-Hommes reflexivity module (OFF-SFC, Zone 2). Black-Litterman optimizer (Zone 3). Commercial security: Laplace mechanism, watermarking, rate limiting, audit logging. 3 commercial + 3 scenario endpoints. 10 params (+2), 9 presets (+2). 538 Python + 178 Julia tests. [Zone 2 + Zone 3] |
| 36 | Historical Scenario Pipeline + Trajectory MC | **COMPLETE 2026-04-05.** 23 historical crises (1973-2023), 7-stage automated pipeline (load/fetch/align/calibrate/simulate/validate/store), 22-parameter calibration registry, frequency alignment, trajectory percentile bands (p5-p95, 15 metrics). 8 new API endpoints (56 total). 2 frontend pages (Scenario Runner + Results). 16 new files. 569 Python + 186 Julia tests (1376 assertions). [Zone 1 + Zone 3 + API + Frontend] |

---

## Phase D: From Working Model to World's Best (Sprints 37-41)

Transform GUHMM from a working AB-SFC simulation into a continuously-running, GPU-accelerated, ML-augmented financial intelligence system with cryptographic proof of predictive accuracy across 23 historical crises. Three parallel tracks: Engine (GPU, validation), Intelligence (ML, live monitoring, trade signals), Frontend (every capability surfaced). See Obsidian `sprints/phase-d-roadmap.md` and `research/strategic-vision-phase-d.md`.

| Sprint | Objective | Key Deliverables |
|--------|-----------|-----------------|
| 37 | GPU Monte Carlo + Systematic Validation Campaign | **COMPLETE 2026-04-06.** CPU-parallel Monte Carlo (Threads.@threads, 8-16x speedup). Statistical tests module (KS, Welch t, Cohen's d, CRPS, DM — Gneiting & Raftery 2007, Diebold & Mariano 1995). Benchmark models (RW, AR1, mean — Drehmann & Juselius 2014). Campaign engine (per-crisis validation, cross-validation matrix, LOO, expanding window, batting average, AUROC via Mann-Whitney U). Optional CUDA.jl post-processing (graceful fallback). 6 new API endpoints (62 total). 2 new frontend pages (Validation Dashboard /validation, Historical Accuracy /accuracy). 19 new files, 12 modified. 0 bugs. 590 Python tests (+21) + 194/194 Julia tests (1407 assertions). [Zone 3 + API + Frontend] |
| 38 | Live Monitoring + Early Warning System | **COMPLETE 2026-04-07.** Automated data ingestion (FRED daily, Yahoo hourly, BIS/ECB/IMF periodic). 20-country live monitoring (C6/G20/FC/EM). Traffic light EWS (6 indicators: credit gap, DSR, HPI deviation, SRISK share, Minsky stage, VIX — Drehmann & Tsatsaronis 2014, Lang et al. 2019, Brownlees & Engle 2017). DTW historical pattern matching (Sakoe & Chiba 1978, Franses & Wiemann 2020) with 13-episode pre-crisis library. Forward projection percentile bands. Alert generator (info/warning/critical on light transitions). SSE real-time push (StreamingResponse). 10 new API endpoints (72 total). 2 new frontend pages (Live Dashboard /monitoring, Country Detail /monitoring/:countryCode). 18 new files, 8 modified. 0 bugs. 644 Python tests (+54) + 202/202 Julia tests (1508 assertions). [Zone 1 + Zone 3 + API + Frontend] |
| 39 | ML Meta-Layer + Trade Signals | **COMPLETE 2026-04-08.** Julia corpus export (CPU-parallel, 15 metrics, Zone 3). Python ML pipeline: corpus builder (synthetic fallback), neural surrogate (sklearn MLP, numpy linear fallback), early warning classifier (RF/GBM/logistic — Holopainen & Sarlin 2017, Beutel et al. 2019), regime predictor (Hamilton 1989 + Laplace smoothing), opportunity identifier (model-vs-market divergence), signal generator (half-Kelly — Thorp 2006), backtester (DSR, PBO — Bailey et al. 2014, Lopez de Prado 2018). 8 new API endpoints (80 total). 2 new frontend pages (Crisis Warning /early-warning-ml, Opportunities /opportunities) — layperson-friendly with tooltips, plain-language explainers, green/amber/red risk coding. 19 new files, 8 modified. 0 bugs. 751 Python tests (+107) + 210/210 Julia tests (1622 assertions). [Zone 3 + API + Frontend] |
| 40 | Cross-Country Contagion + Historical Accuracy Dashboard | **COMPLETE 2026-04-08.** 4-channel contagion engine in Julia: financial (Allen & Gale 2000, MTM losses), trade (Eichengreen et al. 1996, GDP shock propagation), portfolio (Rey 2015/Calvo 1998, ON-SFC capital flight + sudden stops), FX (Dornbusch, exchange rate transmission). 20-country exposure matrix (BIS CBS) + trade matrix (UN Comtrade). Contagion-coupled multi-country simulation. Python accuracy engine: AUROC with bootstrap CI (Mann-Whitney U), DeLong et al. (1988) test, Forbes-Rigobon (2002) heteroscedasticity adjustment, global cycle PC1 (Rey 2015), hierarchy tax EMBI+ correlation, channel ablation, model evolution tracker, AUROC comparison vs BIS/ECB. 23-episode crisis catalog (Reinhart-Rogoff 2009). 6 new API endpoints (86 total). Enhanced /accuracy page (6-panel dashboard: AUROC hero, benchmark comparison BarChart, per-crisis heatmap, channel decomposition, model evolution LineChart, contagion diagnostics). 17 new files, 8 modified. 0 bugs. 779 Python tests (+28) + 222/222 Julia tests (1791 assertions). [Zone 1 + Zone 3 + API + Frontend] |
| 41 | Make It Real — Infrastructure + Real Calibration + Honest Evaluation | **COMPLETE 2026-04-09.** Replaced synthetic accuracy engine with real macro data: 180,126 observations (FRED+Yahoo, 11 countries), juliacall bridge with subprocess fallback, country calibrator, Keen ODE estimator, expanding-window out-of-sample evaluation. AUROC 4Q: 0.792 [0.589, 0.939], beats BIS 0.346 (DeLong p=0.024). 2 significant channels (portfolio, FX). Forbes-Rigobon confirms GFC+Euro contagion. PC1 79.5%. Hierarchy tax EMBI r=0.778. PostgreSQL calibration tables. Frontend honesty banners. 16 new files, 2,734 lines. |
| 42 | Paper + Docker + Black-it Crisis Calibration + Zenodo (FINAL) | **COMPLETE 2026-04-10.** Crisis-specific Black-it calibration for 5 mandatory episodes (GFC 2008, Euro 2010, Taper Tantrum 2013, COVID 2020, Energy 2022) with mechanism-specific parameter subsets and system toggles (production network for COVID, FX for Energy). RFC 3161 trusted timestamps verified end-to-end against FreeTSA.org (OpenSSL 3.5.5). Quarto academic paper (6 sections + 3 appendices, ODD protocol, 30+ references). Docker 5-service deployment (TimescaleDB pg17, Neo4j 2026.02.2, FastAPI, React/nginx, Julia engine). Zenodo DOI metadata. 3 new API endpoints (89 total). 18 new Python tests (797 total) + 223 Julia tests. [Workstream A + B + C] |

---

## V1 -> V2 Scale Comparison

| Aspect | V1 (Sprint 13) | V2 Final (Sprint 42) |
|--------|----------------|----------------------|
| Institutions | 420 | 767 |
| Tiers | 11 | 17 |
| Parameters | 113 | 235 |
| Relationships | 774 | 1,840 |
| Agent types | 8 (aggregate) | 16 (heterogeneous) |
| Countries | 7 | 20 (endogenous contagion) |
| Sectors | 1 | 20 per country |
| Simulation | Python | Julia 1.12.5 (CPU-parallel MC + 4-channel contagion) |
| Database | SQLite | PostgreSQL 17 + TimescaleDB + Neo4j 2026.02.2 |
| Frontend | Dash (5 panels) | React 19 + Vite (22 routes) |
| API endpoints | 0 | 89 |
| Calibration | Illustrative | Black-it + SALib Sobol + crisis-specific (5 episodes) |
| Macro data | None | 180,126 observations (FRED/BIS/ECB/IMF/Yahoo, 11 countries) |
| Regime detection | None | Growth × inflation × credit + live + DTW pattern matching |
| Validation | None | AUROC 0.792 [0.589, 0.939], 23 out-of-sample episodes |
| Evidence system | None | 4-layer SRM + SHA-256 + RFC 3161 timestamps |
| Risk analytics | None | VaR + options + risk parity + SRISK/CoVaR/MES + ML EWS |
| Contagion | None | 4-channel (financial/trade/portfolio/FX) + Forbes-Rigobon |
| Portfolio optimization | None | Black-Litterman (1992) + Kelly criterion (half-Kelly) |
| Deployment | Local only | Docker 5-service + Zenodo DOI |
| Paper | None | Quarto (6 sections + ODD protocol + 30+ references) |
| Reflexivity | None | Soros 1987 OFF-SFC (novel contribution) | Soros 1987 OFF-SFC (novel contribution) |
| Regulatory export | None | EBA + DFAST + FSB | EBA + DFAST + FSB |
| Security | None | Watermarking + perturbation + audit | + JWT auth + Redis rate limiter |
| Scenario pipeline | None | 23 crises + campaign engine + benchmarks | 23 validated + batting average |
| Statistical tests | None | KS, Welch t, Cohen's d, CRPS, DM, DeLong, Forbes-Rigobon | KS, Welch t, Cohen's d, CRPS, DM, DeLong, Forbes-Rigobon |
| ML models | None | 3 (surrogate, early warning, regime) + backtester + signal generator | 3 (surrogate, early warning, regime) |
| Live monitoring | None | 20-country traffic lights + DTW pattern matching + EWS alerts + SSE | Real-time data ingestion + traffic lights + alerts |
| AUROC benchmark | Not measured | Accuracy engine + AUROC comparison vs BIS/ECB | Target > 0.85 (beat BIS/ECB) |
| Deployment | Local only | Local only | Docker + web SaaS |
| Build cost model | — | — | Zero cash outlay (Claude Code + free data) |

---

## Sprint Dependencies

- Phase A sprints (16-21) are sequential — each tier builds on previous
- Phase B sprints (22-30) are sequential — SFC rewrite → agents → evidence system → calibration
- Sprint 29 (evidence system) must precede Sprint 30 (calibration) — can't calibrate without recording
- Sprint 30 (calibration + macro pipeline) produces the data that Phase C serves
- Phase C sprints (31-36) can partially overlap with each other
- Sprint 31 (FastAPI) must precede all downstream API consumers
- Sprint 34 (risk analytics + regulatory exporters) depends on Sprint 31 (FastAPI)
- Sprint 35 (reflexivity + optimizer + commercial security) depends on Sprint 31 (FastAPI) + Sprint 34 (risk analytics)
- Sprint 35 reflexivity module is OFF-SFC (Zone 2 safe pattern, same as RepoMarket/SwapMarket)
- Sprint 36 (scenario pipeline) is the critical path for Phase D — everything depends on one-click pipeline working
- Phase D dependencies:
  - Sprint 37 (GPU + validation) depends on Sprint 36 scenarios
  - Sprint 38 (live monitoring) depends on Sprint 37 calibration
  - Sprint 39 (ML + signals) depends on Sprint 37 corpus + Sprint 38 live data
  - Sprint 40 (contagion + accuracy) depends on Sprint 37 validation results
  - Sprint 41 (paper + deploy) depends on all above

## Three-Zone Safety Architecture

New capabilities follow strict zone separation to protect SFC integrity:
- **Zone 1 (Pre-processing):** Macro pipeline, regime classifier, calibration engine, ontology expansion — feeds INTO engine before simulation. Zero SFC risk.
- **Zone 2 (Simulation loop):** Only reflexivity feedback module (Sprint 35) enters here, as OFF-SFC signal. Same safe pattern as SwapMarket/RepoMarket/FXMarket. No new balance sheets.
- **Zone 3 (Post-processing):** VaR, options pricer, portfolio optimizer, Black-Litterman, regulatory exporters, SRM/evidence, dashboards — reads FROM engine output. Zero SFC risk.

## Sub-Sprint Protocol

When a validation iteration (Sprint 30+) requires structural model changes:
- Sub-sprint naming: Sprint 30.1, 30.2, etc.
- Linear tickets as children of parent VAL project
- Git branches: `feature/sprint-30.1-repo-freeze-mechanism`
- Same conventions: conventional commits, full test suite, SFC verification
