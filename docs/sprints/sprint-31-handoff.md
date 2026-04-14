# Sprint 31 Handoff

**Dates**: 2026-04-03
**Status**: Complete
**Phase**: C (begins)

## Objective

Full Layer 2 API via FastAPI. Academic view (Layer 3a) generation endpoint. Benchmark comparison endpoints. Macro data pipeline integration (FRED/BIS/ECB/IMF/Yahoo endpoints served via FastAPI). Regime classifier API. Phase C begins.

## Completed

- [x] **11 Pydantic response models** added to `src/guhmm/api/models.py` — BenchmarkEntry, BenchmarkListResponse, DistributionEntry, DistributionListResponse, ProvenanceEntry, ProvenanceListResponse, EventEntry, EventListResponse, MacroSourceInfo, MacroSeriesResponse, RegimeClassifyRequest, RegimeSequenceRequest, RegimeResponse, AcademicViewResponse
- [x] **Benchmarks router** (`src/guhmm/api/routes/benchmarks.py`) — GET /api/v1/runs/{id}/benchmarks with metric filter. Queries simulation_benchmarks table.
- [x] **Distributions router** (`src/guhmm/api/routes/distributions.py`) — GET /api/v1/runs/{id}/distributions with scenario filter. Queries simulation_distributions table.
- [x] **Provenance router** (`src/guhmm/api/routes/provenance.py`) — GET /api/v1/runs/{id}/provenance. Queries simulation_provenance table.
- [x] **Events router** (`src/guhmm/api/routes/events.py`) — GET /api/v1/runs/{id}/events with event_type + quarter filters. Queries simulation_events table.
- [x] **Macro router** (`src/guhmm/api/routes/macro.py`) — GET /sources (5 fetchers, 31 series), GET /series with date/country filters. Queries macro_series table.
- [x] **Calibration router** (`src/guhmm/api/routes/calibration.py`) — POST /classify (single quarter), POST /classify-sequence (multi-quarter), GET /thresholds. Wraps regime_classifier.py with custom threshold support.
- [x] **Evidence router** (`src/guhmm/api/routes/evidence.py`) — GET /academic-view/{id} aggregating Layer 2 with ODD/TRACE/FAIR filtering. Renames internal variables (omega -> wage_share), rounds to 4 sig figs, includes static ODD methodology metadata.
- [x] **CORS updated** to allow POST (for calibration endpoints)
- [x] **30 new tests** in `tests/test_api_sprint31.py` — all pass
- [x] **380/380 Python tests**, **146/146 Julia tests (1177 assertions)** — 0 regressions

## Not Completed (carry forward to Sprint 32)

- POST /macro/fetch — external API fetching via HTTP endpoint deferred. Sprint 31 serves stored data only. Fetching remains a pipeline/CLI operation.
- Simulation execution via API — no POST endpoint to trigger Julia simulations. Deferred to Sprint 35 (custom scenario API).

## Key Decisions

1. **Read-only macro API** — decided against POST /fetch endpoints that would call external APIs from request handlers. Long-running external HTTP calls don't belong in API request lifecycle. Data fetching stays as pipeline operation (CLI/Julia bridge).
2. **Academic view variable renaming** — internal names (omega, lambda, debt_ratio) mapped to domain terms (wage_share, employment_rate, private_debt_to_gdp) in Layer 3a. This implements validation-framework.md Layer 3a filtering rules.
3. **Static ODD methodology** — the academic view includes a version-stamped ODD protocol block. This will be updated as the model evolves but is not dynamically generated from code.
4. **Calibration POST endpoints** — regime classifier uses POST (not GET) because it accepts structured request bodies. CORS updated to allow POST from localhost origins.
5. **In-memory store pattern preserved** — all 7 new routers follow Sprint 30's pattern: try DB, fall back to in-memory store. Enables testing without PostgreSQL.

## Technical Debt Introduced

- None significant. Clean additive sprint.

## Dependencies for Next Sprint (32: Ontology Explorer + Run Browser)

- Layer 4 registry endpoints (GET /runs) are operational — front-end can read run list
- Layer 2 analysis + benchmarks + distributions endpoints operational — front-end can display run details
- Events endpoint operational — iteration timeline can show stress triggers
- Academic view endpoint operational — publishable export available

## Test Failures During Development

1. **`test_health_returns_ok`** — Sprint 30 test hardcoded `assert data["sprint"] == 30`. After bumping HealthResponse.sprint to 31, assertion failed. Fix: updated test_api.py to expect 31. Root cause: version-pinned assertion, expected behavior on sprint bump.

No other failures encountered.

## Files Changed

### New Files (8)
```
src/guhmm/api/routes/benchmarks.py      ~90 lines
src/guhmm/api/routes/distributions.py   ~90 lines
src/guhmm/api/routes/provenance.py      ~70 lines
src/guhmm/api/routes/events.py          ~95 lines
src/guhmm/api/routes/macro.py           ~145 lines
src/guhmm/api/routes/calibration.py     ~120 lines
src/guhmm/api/routes/evidence.py        ~230 lines
tests/test_api_sprint31.py              ~400 lines
```

### Modified Files (4)
```
src/guhmm/api/models.py     +165 lines (11 new Pydantic models)
src/guhmm/api/main.py       rewritten (7 new router imports, CORS POST)
src/guhmm/api/routes/health.py   sprint 30 -> 31
tests/test_api.py            sprint 30 -> 31
```

## Endpoint Summary (15 total)

| # | Endpoint | Method | Sprint | Purpose |
|---|----------|--------|--------|---------|
| 1 | /api/v1/health | GET | 30 | Health check |
| 2 | /api/v1/runs | GET | 30 | List runs (Layer 4) |
| 3 | /api/v1/runs/{id} | GET | 30 | Run detail |
| 4 | /api/v1/runs/{id}/analysis | GET | 30 | Layer 2 analysis |
| 5 | /api/v1/runs/{id}/srm | GET | 30 | Full SRM export |
| 6 | /api/v1/runs/{id}/benchmarks | GET | 31 | GUHMM vs DSGE/VAR/observed |
| 7 | /api/v1/runs/{id}/distributions | GET | 31 | Monte Carlo CIs |
| 8 | /api/v1/runs/{id}/provenance | GET | 31 | Calibration chain |
| 9 | /api/v1/runs/{id}/events | GET | 31 | Simulation events |
| 10 | /api/v1/macro/sources | GET | 31 | Fetcher catalog |
| 11 | /api/v1/macro/series | GET | 31 | Stored macro data |
| 12 | /api/v1/calibration/thresholds | GET | 31 | Default thresholds |
| 13 | /api/v1/calibration/classify | POST | 31 | Single regime |
| 14 | /api/v1/calibration/classify-sequence | POST | 31 | Regime sequence |
| 15 | /api/v1/evidence/academic-view/{id} | GET | 31 | Layer 3a view |
