# GUHMM V3 — Global Unified Heterodox Macroeconomic Model

Live Intelligence System: real institutional data, 24/7 regulatory filing parsers, testable consolidation hypothesis.
Repo: github.com/AftabGP/GUHMM-V3 (private) | Target: peer-reviewed heterodox economics journal
**PI**: Muhammad Aftab Ali, BSc, MSc (Economics)

## V3 vs V2

V2 (48 sprints, frozen 2026-04-14) demonstrated the framework: 16 agents, 20 countries, 4-channel contagion. But it overpredicts crisis severity 3-70x because institutions start from stylized identical balance sheets.

V3 fixes this by:
1. **Real initial conditions** — initialize from actual CET1, leverage, derivative positions (SEC EDGAR, FFIEC, EBA)
2. **Live ontology** — 24/7 parsing of regulatory filings to maintain real-time institutional positions
3. **Consolidation hypothesis** — testable: do crises systematically reduce players and concentrate control?
4. **Intent premium** — compare structural model (endogenous failure) vs intent-augmented model (political economy). Delta = measurable intent.

## V3 Sprint Protocol (8 Steps — NON-NEGOTIABLE)

Every sprint follows this lifecycle:

| Step | Name | Gate |
|------|------|------|
| 1 | **RESEARCH** | Academic literature review (min 5 papers), data source audit, gap analysis |
| 2 | **PLAN** | Write sprint plan to Obsidian with research question, hypotheses, decisions, success criteria |
| 3 | **APPROVE** | PI reviews plan, signs off on key decisions before any implementation |
| 4 | **IMPLEMENT** | Code, test, verify. All changes via conventional commits. SFC verification on every simulation step |
| 5 | **EVIDENCE** | RFC 3161 trusted timestamps + OpenTimestamps blockchain anchoring on all artifacts |
| 6 | **DOCUMENT** | Update Obsidian (plan + close), CLAUDE.md, sprint-roadmap |
| 7 | **AUDIT** | Run parallel audit agents (code review, security). Fix all findings |
| 8 | **CLOSE** | Mark sprint complete. Update CLAUDE.md, sprint-roadmap, test registry |

## Tech Stack

- **Julia 1.12.5** — simulation engine (V2 foundation, 85-90% code reuse)
- **Python 3.12.10** — institution fetchers, parsers, ML, FastAPI backend
- **PostgreSQL 17 + TimescaleDB** — relational store, time series, institution positions
- **Neo4j 2026.02.2** — institutional network graph, GDS centrality/contagion
- **React 19 + TypeScript** — web frontend (redesigned from V2's 22 routes)
- **edgartools** — SEC EDGAR XBRL API wrapper (Apache-2.0)
- **arelle-release** — EBA Pillar 3 iXBRL parser (Apache-2.0)
- **pdfplumber** — PDF table extraction for ISDA/Japanese filings (MIT)

## Directory Structure

```
V3/
├── CLAUDE.md                         # THIS FILE
├── engine/                           # Julia simulation package (V2 foundation)
│   ├── Project.toml
│   ├── src/
│   │   ├── GUHMM.jl                 # Package entry — import, NOT using, for shared names
│   │   ├── agents/                   # 16 agent modules
│   │   ├── dynamics/                 # Keen ODE + financial conditions
│   │   ├── markets/                  # Swap, repo, reflexivity
│   │   ├── contagion/               # 4-channel engine
│   │   ├── evidence/                # SRM, DB, validation, campaign
│   │   ├── statistics/              # Tests, benchmarks, DTW
│   │   ├── risk/                    # Options, VaR, risk parity
│   │   ├── ml/                      # Corpus export
│   │   ├── accounting/ledger.jl     # SFC enforcement
│   │   ├── simulation.jl            # V3: init_agents + init_agents_from_data + init_simulation_from_data
│   │   ├── multi_country.jl         # V3: country config from real data
│   │   ├── monte_carlo.jl           # CPU-parallel replications
│   │   ├── data_loader.jl           # Sprint 53: BankInitData, load_initial_conditions, validate_bank_data
│   │   └── graphify-out/            # Architecture knowledge graph (graph.json + graph.html)
│   └── test/runtests.jl
├── src/                              # Python pipeline + API
│   └── guhmm/
│       ├── macro/                    # V2 macro fetchers (FRED/BIS/ECB/IMF/Yahoo)
│       ├── fetchers/                 # NEW: institution-level fetchers
│       │   ├── base_institution_fetcher.py
│       │   ├── edgar_fetcher.py      # SEC EDGAR (Sprint 50)
│       │   ├── ffiec_fetcher.py      # FFIEC Call Reports (Sprint 51)
│       │   ├── eba_fetcher.py        # EBA Transparency Exercise (Sprint 51)
│       │   ├── cross_validator.py    # Cross-source validation (Sprints 51-52)
│       │   ├── dfast_fetcher.py      # Fed DFAST stress tests (Sprint 52)
│       │   ├── bis_cbs_fetcher.py    # BIS CBS bilateral exposures (Sprint 52)
│       │   ├── imf_fsi_fetcher.py    # IMF FSI country indicators (Sprint 52)
│       │   ├── persistence.py        # PostgreSQL read/write (Sprint 52)
│       │   └── initial_conditions.py # Python→JSON bridge for Julia (Sprint 53)
│       ├── parsers/                  # NEW: XBRL + PDF extraction
│       │   ├── xbrl_parser.py        # arelle wrapper for EBA
│       │   └── pdf_extractor.py      # pdfplumber + Claude API fallback
│       ├── calibration/              # Black-it, Sobol, Julia bridge
│       ├── risk/                     # Systemic risk, regulatory exporters
│       ├── ml/                       # Neural surrogate, early warning, regime predictor
│       ├── pipeline/                 # Scenario runner, validation campaign
│       ├── consolidation/            # NEW (Sprint 54): HHI, acquisitions, taxpayer transfers
│       └── api/                      # FastAPI backend
├── frontend/                         # React + TypeScript + Vite
├── paper/                            # V3 paper (Sprint 58)
├── scripts/
│   ├── create_institution_positions.sql  # NEW: V3 schema
│   ├── create_evidence_tables.sql        # V2 carry-forward
│   └── create_macro_tables.sql           # V2 carry-forward
├── docs/
│   ├── claude/                       # CLAUDE.md imports
│   ├── data-sources.md              # Complete data source inventory
│   └── security-baseline.md         # Security threat model + requirements
├── config/
├── data/                             # Gitignored
└── tests/                            # Python tests
```

## Current Sprint: 54 — Consolidation Metrics

**Status:** NOT STARTED

**Previous sprints:**

### Sprint 53 — Real Initial Conditions (COMPLETE, closed 2026-04-16)

**Bridge Track (Python → JSON → Julia):**
1. initial_conditions.py — Python orchestrator: source priority resolution, FX conversion (D2), residuals (D3), SFC enforcement, fallback chain, confidence scoring — COMPLETE
2. data_loader.jl — Julia JSON reader: BankInitData struct, InitialConditions, validate_bank_data, bank_data_to_agent, load_initial_conditions — COMPLETE
3. BankingSystem(bank_data::Vector{BankInitData}) — new constructor via multiple dispatch (D1), market shares from actual total_assets — COMPLETE
4. init_agents_from_data(config, ic) — data-driven agent initialization, SFC cross-sector identity adjustment (deposits, bonds, loans, reserves, CB advances) — COMPLETE
5. init_simulation_from_data(config, filepath) — graceful V2 fallback on missing/invalid file — COMPLETE
6. 15 Julia tests (T261-T275) + 35 Python tests — COMPLETE

**Design decisions:** D1 (extend BankingSystem via multiple dispatch, no new module), D2 (Python handles all FX conversion to USD millions before JSON), D3 (two residuals: hqla_other = asset-side, interbank_borrowing = liability-side)
**Tests:** 2284 Julia tests passed (260 existing + 24 new assertions), 230 fetcher tests passed (195 existing + 35 Sprint 53), 0 failed
**Files:** initial_conditions.py (new, ~380 lines), data_loader.jl (new, ~237 lines), banking_system.jl (+35 lines), simulation.jl (+90 lines), GUHMM.jl (+8 lines), runtests.jl (+210 lines), test_initial_conditions.py (new, ~370 lines)

### Sprint 52 — DFAST + BIS CBS + IMF FSI + Persistence + Multi-Source Validation (COMPLETE, closed 2026-04-15)

**Data Track:**
1. DFASTFetcher — Excel workbook parsing, 10 field patterns, bank name matching — COMPLETE
2. BISCBSFetcher — SDMX API, 20×20 ExposureMatrix, C1 ultimate risk basis — COMPLETE
3. IMFFSIFetcher — SDMX JSON API, 6 FSI indicators, country profiles — COMPLETE
4. persistence.py — PostgreSQL read/write (institution_positions hypertable) — COMPLETE
5. Cross-validator extended — FFIEC-vs-DFAST, institution-vs-FSI, MultiSourceValidationReport — COMPLETE
6. DFAST_MAPPINGS (10 fields) added to field_mappings.py — COMPLETE
7. DTCC deferred (anonymized data, FFIEC RC-L provides bank-level notionals) — DECISION D5
8. 77 new tests — COMPLETE

**Key decisions:** D1 (pattern matching > year dispatch), D2 (country-level only, bank disaggregation Sprint 53), D3 (FSI = sanity check only), D5 (DTCC deferred)
**Tests:** 156 fetcher tests passed (79 Sprint 51 + 77 Sprint 52), 0 failed

### Sprint 51 — FFIEC + EBA Fetchers + Cross-Source Validation (COMPLETE, closed 2026-04-15)

**Data Track:**
1. FFIECFetcher — bulk TSV parsing, 21 MDRM-coded fields, 6 schedules — COMPLETE
2. EBAFetcher — Transparency Exercise CSV parsing, 15 fields, sovereign exposures — COMPLETE
3. Cross-source validator — EDGAR vs FFIEC, 5 overlapping fields, tolerance checks — COMPLETE
4. FFIEC_MAPPINGS (21 fields) + EBA_MAPPINGS (15 fields) — COMPLETE
5. EU_GSIBS (7 banks), UK_CH_GSIBS (4 banks), RSSD mappings — COMPLETE
6. 79 new tests — COMPLETE

**G-SIB coverage:** 8 US (via CIK + RSSD) + 7 EU + 4 UK/CH (via LEI) = 19 G-SIBs
**Tests:** 118 fetcher tests passed, 0 failed (39 Sprint 50 + 79 Sprint 51)

### Sprint 50 — SEC EDGAR + Security Hardening (COMPLETE, closed 2026-04-15)

**Data Track:**
1. InstitutionFetcher ABC (base_institution_fetcher.py) — COMPLETE
2. EDGARFetcher for 8 US G-SIBs (edgartools, 10-K/10-Q XBRL) — COMPLETE
3. Two-tier field mapping (12 fields: 8 Tier 1 + 4 Tier 2) — COMPLETE
4. Models: FieldExtraction, FilingRecord, InstitutionFetchResult — COMPLETE
5. 39 fetcher tests — COMPLETE

**Security Track (5 CRITICAL/HIGH findings closed):**
1. Julia bridge code injection — parameter whitelist + regex validation + bounds checking — COMPLETE
2. Hardcoded watermark key — fail-closed env var lookup — COMPLETE
3. No API auth — JWT HS256 (PyJWT), admin role, localhost dev bypass — COMPLETE
4. Docker source leakage — multi-stage builds, non-root user — COMPLETE
5. DB plaintext — sslmode=require in docker-compose — COMPLETE
6. 30 security tests (16 param validation + 14 JWT auth) — COMPLETE

**Tests:** 137 passed, 0 failed (39 fetcher + 30 security + 68 existing)

### Sprint 49 — V3 Foundation (COMPLETE, closed 2026-04-14)

1. V3 repo initialized with V2 foundation — COMPLETE
2. Graphify knowledge graph (286 nodes, 335 edges) — COMPLETE
3. Architecture decisions D1-D6 documented — COMPLETE
4. Ontology gap audit (867 → 1,200 target) — COMPLETE
5. Data source inventory (12 sources, ~3.2M observations) — COMPLETE
6. Live ontology schema DDL — COMPLETE
7. V3 CLAUDE.md — THIS FILE
8. Security baseline document — COMPLETE

## Sprint Roadmap (V3: Sprints 49-58)

| Sprint | Phase | Objective | Key Deliverable |
|--------|-------|-----------|----------------|
| 49 | Foundation | Deep Research + Ontology Audit | V3 repo, Graphify, D1-D6 decisions, data source inventory |
| 49.5 | Foundation | Frontend Rebuild | 22 routes → 6 power views, operational workstation |
| 50 | Data | SEC EDGAR Fetcher | Real US G-SIB balance sheets (8 banks, 2009-present) |
| 51 | Data | FFIEC + EBA Fetchers | Full US Call Reports + EU Pillar 3 data |
| 52 | Data | Remaining Sources + Validation | DFAST, BIS, IMF, DTCC + cross-source validation |
| 53 | Engine | Real Initial Conditions | init_agents_from_data(), overprediction answer |
| 54 | Analysis | Consolidation Metrics | HHI tracking, acquisition probability, taxpayer transfers |
| 55 | Engine | 24/7 Live Agents | APScheduler orchestrator, filing monitors, alerts |
| 56 | Analysis | Intent Premium | Structural vs intent-augmented model, delta measurement |
| 57 | Validation | Position Similarity | Same G-SIBs, same positions before each crisis? |
| 58 | Paper | V3 Paper + Publication | Consolidation hypothesis results, intent premium findings |

## V2 Reference

- Path: C:\ClaudeProjects\GUHMM\V2\ — 48 sprints, frozen 2026-04-14
- 260 Julia tests (2,222 assertions), 821 Python tests
- V3 current: 2,284 Julia assertions, 230 fetcher tests
- DO NOT modify V2 files

## Key Conventions

- **Commits:** `feat|fix|docs|refactor|test|chore(scope): description`
- **Sole authorship:** All commits attributed to PI only. No co-author attributions.
- **Branches:** `feature/short-description`, `fix/short-description`
- **Julia naming:** `snake_case` functions, `PascalCase` types, `SCREAMING_SNAKE` constants
- **Python naming:** PEP 8, Google-style docstrings, Ruff linting
- **SFC rule:** every financial asset is someone's liability — all changes via `transfer!()`, `create_loan!()`, `issue_bond!()`
- **DB queries:** parameterized ONLY — never string interpolation
- **Secrets:** NEVER in code — managed via `op run` (1Password), env vars only
- **Data fetchers:** Extend `InstitutionFetcher` base class. No Apify. Custom Python only.
- **XBRL:** SEC EDGAR → edgartools (pre-parsed JSON). EBA Pillar 3 → arelle. No py-xbrl (GPL).
- **PDF extraction:** pdfplumber primary. No PyMuPDF (AGPL). Claude API fallback for complex tables.

## Security Requirements (NON-NEGOTIABLE)

- NEVER display tokens, API keys, or passwords in output
- NEVER read .env files
- NEVER commit secrets, credentials, or API keys
- JWT authentication required before any non-localhost API deployment
- Julia bridge parameters must be validated against whitelist before seval()
- Watermark keys loaded from environment, never hardcoded
- Docker multi-stage builds — source code excluded from final images
- TLS enforcement on all database connections in production
- All external data fetcher responses validated before database insertion
- See `docs/security-baseline.md` for full threat model

## What NOT To Do

- NEVER modify V2 files (C:\ClaudeProjects\GUHMM\V2\)
- NEVER set stock variables directly — all changes through ledger functions
- NEVER use `using .SubModule` for shared names in GUHMM.jl — use `import` + dispatch wrappers
- NEVER force-overwrite SFC reconciliation — if balances don't match, it's a BUG
- NEVER hardcode paths — use env vars or relative paths
- NEVER put secrets in code or read .env files
- NEVER use Apify actors — custom Python fetchers only
- NEVER use GPL/AGPL libraries (py-xbrl, PyMuPDF) — Apache-2.0/MIT only
- NEVER skip the 8-step sprint protocol
- NEVER implement before PI plan approval (Step 3)
- NEVER add AI co-author attributions to commits or documents

## Detailed References

@docs/claude/research-foundation.md — research question, 5 measurements, 8 open questions
@docs/claude/pillars.md — 6 pillars with Julia module mapping
@docs/claude/tech-stack.md — database schemas, packages, infra
@docs/claude/agent-types.md — full agent taxonomy, balance sheets, behavioral rules
@docs/claude/coding-standards.md — style guides, testing requirements
@docs/claude/frontend.md — React frontend architecture
@docs/claude/validation-framework.md — 4-layer evidence system
@docs/security-baseline.md — threat model, security requirements
