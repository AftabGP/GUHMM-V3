# Sprint 32 Handoff — Ontology Explorer + Run Browser

**Dates**: 2026-04-04
**Status**: Complete
**Phase**: C (Web Platform + Competitive Capabilities)

## Completed

### Track A: Backend — 8 Ontology API Endpoints
- `src/guhmm/api/routes/ontology.py` (NEW, 718 lines) — 8 endpoints with parameterized SQL + in-memory fallback
- `src/guhmm/api/models.py` (+129 lines) — 12 new Pydantic models for ontology entities
- `src/guhmm/api/main.py` — registered ontology router, updated docstring to Sprint 32
- `src/guhmm/api/routes/health.py` — sprint bump 31 → 32
- `tests/test_api_sprint32.py` (NEW, 409 lines) — 31 new ontology tests
- `tests/test_api.py` — sprint assertion updated to 32
- `tests/test_api_sprint31.py` — sprint assertion updated to 32

### Track B: Frontend — React + TypeScript + Vite
- `frontend/` (NEW directory, 26 source files, ~2,200 lines)
- Vite + React 19 + TypeScript strict + Tailwind v4 + TanStack Query v5 + Recharts + React Router v7
- 9 routes: Dashboard, Run Browser, Run Detail, Ontology Explorer, Institution Detail, Parameters, Parameter Detail, Legal Browser, Legal Detail
- 6 UI primitives: Card, Badge, Skeleton, Input, Select, Table
- 3 layout components: RootLayout, NavSidebar, PageHeader
- Typed API layer (lib/api.ts) with 26 interfaces matching all 30 Pydantic models
- 3 TanStack Query hook files (use-health, use-runs, use-ontology)
- `pnpm build` succeeds — zero TS errors

### Endpoint Summary (23 total)

| # | Sprint | Method | Path | Description |
|---|--------|--------|------|-------------|
| 1 | 30 | GET | `/api/v1/health` | System health |
| 2 | 30 | GET | `/api/v1/runs` | Layer 4 registry (paginated) |
| 3 | 30 | GET | `/api/v1/runs/{run_id}` | Run detail |
| 4 | 30 | GET | `/api/v1/runs/{run_id}/analysis` | Layer 2 analysis |
| 5 | 30 | GET | `/api/v1/runs/{run_id}/srm` | Full SRM export |
| 6 | 31 | GET | `/api/v1/runs/{run_id}/benchmarks` | Benchmark comparison |
| 7 | 31 | GET | `/api/v1/runs/{run_id}/distributions` | Monte Carlo CIs |
| 8 | 31 | GET | `/api/v1/runs/{run_id}/provenance` | Calibration chain |
| 9 | 31 | GET | `/api/v1/runs/{run_id}/events` | Simulation events |
| 10 | 31 | GET | `/api/v1/macro/sources` | Macro data sources |
| 11 | 31 | GET | `/api/v1/macro/series` | Macro time series |
| 12 | 31 | GET | `/api/v1/calibration/thresholds` | Regime thresholds |
| 13 | 31 | POST | `/api/v1/calibration/classify` | Regime classify |
| 14 | 31 | POST | `/api/v1/calibration/classify-sequence` | Regime sequence |
| 15 | 31 | GET | `/api/v1/evidence/academic-view/{run_id}` | Layer 3a view |
| 16 | 32 | GET | `/api/v1/ontology/summary` | Ontology statistics |
| 17 | 32 | GET | `/api/v1/ontology/institutions` | Institution list |
| 18 | 32 | GET | `/api/v1/ontology/institutions/{id}` | Institution detail |
| 19 | 32 | GET | `/api/v1/ontology/parameters` | Parameter list |
| 20 | 32 | GET | `/api/v1/ontology/parameters/{id}` | Parameter detail |
| 21 | 32 | GET | `/api/v1/ontology/relationships` | Relationship list |
| 22 | 32 | GET | `/api/v1/ontology/legal-bases` | Legal basis list |
| 23 | 32 | GET | `/api/v1/ontology/legal-bases/{id}` | Legal basis detail |

## Not Completed (carry forward)

- None — all Sprint 32 objectives met.

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| Tailwind v4 (CSS-first) over v3 | No tailwind.config.ts needed, CSS `@theme` directive, smaller config surface |
| TanStack Query v5 for server state | All data is server-sourced; caching + loading/error states built-in |
| Recharts over D3 | React-native, declarative API, sufficient for bar/line charts |
| Consolidated pages over split components | 9 pages with inline tables/charts vs 56 tiny component files — less indirection |
| In-memory fallback from Python data modules | Same source as DB population — canonical truth without requiring live DB |
| Dark theme (zinc palette) | Monospace font + dark theme signals "engineering tool", consistent with terminal aesthetic |
| Vite proxy `/api` → backend | Eliminates CORS complexity in development, already configured in main.py |

## Technical Debt Introduced

| Debt | Suggested Resolution |
|------|---------------------|
| Chunk size warning (~700KB bundle) | Code-split with dynamic `import()` for Recharts-heavy pages (Sprint 33+) |
| Unused Vite scaffold assets (hero.png, vite.svg, icons.svg) | Delete in next sprint cleanup |
| No frontend tests | Add Vitest + React Testing Library in Sprint 33-34 |
| No error boundary component | Add React error boundary wrapping routes in Sprint 33 |

## Dependencies for Next Sprint (33)

- Frontend scaffold operational — Sigma.js graph component will mount inside existing layout
- Neo4j MCP available for Cypher queries — graph data source
- `ontology/relationships` endpoint provides edge data for graph visualization
- May need WebSocket or SSE endpoint for real-time contagion animation

## Test Summary

| Suite | Tests | Status |
|-------|-------|--------|
| Python (pytest) | 416 | ALL PASS |
| Julia (runtests.jl) | 146 (1177 assertions) | ALL PASS (no engine changes) |
| TypeScript (tsc) | strict mode build | ZERO errors |

## Files Changed

| File | Action | Lines |
|------|--------|-------|
| `src/guhmm/api/routes/ontology.py` | NEW | 718 |
| `src/guhmm/api/models.py` | EDIT | +129 |
| `src/guhmm/api/main.py` | EDIT | +8 |
| `src/guhmm/api/routes/health.py` | EDIT | +1 |
| `tests/test_api_sprint32.py` | NEW | 409 |
| `tests/test_api.py` | EDIT | +1 |
| `tests/test_api_sprint31.py` | EDIT | +3 |
| `frontend/` (26 source files) | NEW | ~2,200 |
| `frontend/` (config files) | NEW | ~120 |
| **Total** | **~34 files** | **~3,600** |
