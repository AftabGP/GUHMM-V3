# Sprint 36 Handoff

**Dates**: 2026-04-05
**Status**: Complete

## Completed

### Julia Engine — Trajectory Monte Carlo (`engine/src/monte_carlo.jl`)
- Full per-quarter recording across all replications (not just final-quarter)
- 15 metrics tracked: GDP, credit, bond_yield, cet1_ratio, hpi, repo_rate, swap_rate, fx_rate, energy_price, sentiment_index, chartist_weight, cb_balance_sheet, leverage_ratio, lcr, nsfr
- `PercentileBand` struct with p5/p25/p50/p75/p95 bands per metric
- `TrajectoryConfig` and `TrajectoryResults` structs
- `run_trajectory_monte_carlo()` and `compute_percentile_bands()` functions
- 8 new Julia tests (T179-T186, ~102 assertions): construction, dimensions, ordering, positivity, seed divergence, stress widening, timing

### Scenario Pipeline (`src/guhmm/pipeline/`)
- `ScenarioRunner` — 7-stage automated pipeline: load, fetch, align, calibrate, simulate, validate, store
- `PipelineResult` with stages, validation verdicts, trajectory data, SRM hash
- In-memory job store with `get_job()`, `list_jobs()`, `clear_jobs()`
- Synthetic data fallback when FRED/Yahoo unavailable (CI-safe)

### Calibration Infrastructure (`src/guhmm/calibration/`)
- `param_registry.py` — 22-parameter registry with bounds, groups, defaults, units
- `frequency_alignment.py` — Quarterly aggregation (last/mean) + annual-to-quarterly interpolation
- Groups: macro, reflexivity, international, banking, real_estate, production

### Scenario Library (`config/scenarios/`)
- 23 historical crises spanning 1973-2023
- Each with: date_range, severity, region, pillars_tested, data_mappings (FRED/Yahoo), acceptance_criteria, calibration_targets, initial_conditions
- Crises: oil_shock_1973, volcker_1980, latam_debt_1982, black_monday_1987, japan_bubble_1990, erm_crisis_1992, tequila_1994, asian_crisis_1997, ltcm_1998, dotcom_2000, argentina_2001, gfc_2008, euro_sovereign_2010, taper_tantrum_2013, china_deval_2015, brexit_2016, repo_spike_2019, covid_2020, archegos_2021, uk_ldi_2022, svb_2023, turkey_lira_2021, crypto_2022

### API Endpoints — 8 new (`src/guhmm/api/routes/scenarios.py`)
- `GET /api/v1/scenarios` — Library listing with severity/region filters
- `GET /api/v1/scenarios/{scenario_id}` — Full scenario detail (LAST route to avoid catch-all)
- `POST /api/v1/scenarios/run` — Execute pipeline (sync)
- `GET /api/v1/scenarios/jobs` — List all jobs
- `GET /api/v1/scenarios/jobs/{job_id}/status` — Job status
- `GET /api/v1/scenarios/jobs/{job_id}/results` — Full results with stages + verdicts
- `GET /api/v1/scenarios/jobs/{job_id}/trajectories` — Percentile bands per metric
- `GET /api/v1/scenarios/jobs/{job_id}/distributions` — Distribution summary with metric/quarter filters
- `GET /api/v1/scenarios/calibration/parameters` — 22-parameter registry
- Total: 56 API endpoints (48 + 8)

### Frontend — 2 new pages + nav link
- `pages/scenarios.tsx` — Scenario Runner: card grid (23 scenarios), search/severity filter, run button, recent jobs
- `pages/scenario-results.tsx` — Results: summary cards, pipeline stages, acceptance criteria, trajectory charts (Recharts AreaChart p5-p95), calibrated params
- `hooks/use-scenarios.ts` — 6 TanStack Query hooks
- `App.tsx` — 2 new routes (/scenarios, /scenarios/:jobId)
- `nav-sidebar.tsx` — Scenario Runner link with History icon

### Tests
- 31 new Python tests (`tests/test_api_sprint36.py`): scenario library (6), pipeline execution (6), trajectories (4), calibration (2), runner unit (6), data alignment (6), health version (1)
- 8 new Julia tests (T179-T186): trajectory Monte Carlo
- Version bump: 4.0.0 -> 5.0.0, sprint 35 -> 36

## Not Completed (carry forward)
- Dashboard integration with cumulative accuracy metrics (deferred to Sprint 37)
- Cross-validation matrix visualization (deferred to Sprint 37)
- Real-time early warning alert system (deferred to Sprint 37)

## Key Decisions
- **Route ordering**: `{scenario_id}` path parameter is a catch-all — placed LAST in scenarios.py to avoid intercepting `/jobs`, `/run`, `/calibration`
- **Synthetic data fallback**: Pipeline uses synthetic FRED/Yahoo data when APIs unavailable, enabling offline/CI testing
- **22-parameter registry**: Expanded from 6 calibration params to 22, covering macro, reflexivity, international, banking, real_estate, production groups
- **Sentinel defaults**: `policy_rate_override` uses -1.0 as sentinel ("use Taylor rule"), outside normal bounds — tests skip this in bounds validation
- **Frequency alignment**: Quarterly aggregation supports "last" (default) and "mean" methods; annual interpolation uses linear interp

## Technical Debt Introduced
- Pipeline runs synchronously — async execution with job queue would improve UX for long-running scenarios
- Trajectory data stored in-memory (Python dict) — should persist to PostgreSQL for cross-session access
- No real FRED/Yahoo data fetching in pipeline yet — synthetic fallback only

## Dependencies for Next Sprint
- Sprint 37 (Paper + Docker + DOI) needs all 23 scenarios validated against real data
- Dashboard early warning system depends on trajectory data format established here
- Cross-validation matrix needs job results comparison infrastructure from this sprint

## Files Changed

### New Files (16)
| File | Lines | Purpose |
|------|-------|---------|
| `config/scenarios/__init__.py` | ~5 | Package init |
| `config/scenarios/scenario_library.py` | ~800 | 23 historical crisis definitions |
| `src/guhmm/pipeline/__init__.py` | ~5 | Package init |
| `src/guhmm/pipeline/scenario_runner.py` | ~350 | 7-stage pipeline runner |
| `src/guhmm/calibration/frequency_alignment.py` | ~90 | Quarterly aggregation + annual interpolation |
| `src/guhmm/api/routes/scenarios.py` | ~360 | 8 scenario API endpoints |
| `frontend/src/pages/scenarios.tsx` | ~180 | Scenario Runner page |
| `frontend/src/pages/scenario-results.tsx` | ~310 | Scenario Results page |
| `frontend/src/hooks/use-scenarios.ts` | ~60 | TanStack Query hooks |
| `scripts/run_scenario.py` | ~40 | CLI scenario runner |
| `tests/test_api_sprint36.py` | ~430 | 31 Python tests |
| `tests/conftest.py` | ~10 | Pytest fixtures |

### Modified Files (13)
| File | Changes |
|------|---------|
| `engine/src/monte_carlo.jl` | +170 lines: trajectory MC structs + functions |
| `engine/src/GUHMM.jl` | +5 exports for trajectory MC |
| `engine/test/runtests.jl` | +8 tests (T179-T186) |
| `src/guhmm/api/main.py` | +scenarios router, version 5.0.0 |
| `src/guhmm/api/models.py` | +11 Pydantic models, version 5.0.0 |
| `src/guhmm/calibration/param_registry.py` | 6 -> 22 parameters |
| `frontend/src/lib/api.ts` | +6 types, +7 fetch functions |
| `frontend/src/App.tsx` | +2 routes |
| `frontend/src/components/layout/nav-sidebar.tsx` | +1 nav link |
| `tests/test_api.py` | version 5.0.0 |
| `tests/test_api_sprint31-34.py` | version 5.0.0 |
| `tests/test_calibration.py` | sentinel param skip |

## Test Results
- **Julia:** 186/186 tests (1376 assertions) — ALL PASS
- **Python:** 569 tests — ALL PASS
- **Frontend:** `pnpm build` — zero TS errors
