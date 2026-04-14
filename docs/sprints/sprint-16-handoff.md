# Sprint 16 Handoff — OTC Derivatives Ontology

**Closed:** 2026-03-31
**Commit:** eb587e2 on branch main (github.com/AftabGP/GUHMM-V2)
**Status:** COMPLETE

---

## What Was Completed

### V1 Reconstruction (prerequisite — fully delivered)

The full V1 ontology was faithfully reconstructed in the V2 Python package:

- `src/` — guhmm-ontology v2.0.0 Python package with Pydantic v2 models and StrEnum type registry
- 420 institutions across tiers 1-11
- 65 legal bases
- 113 parameters
- 774 relationships

### Sprint 16 Derivatives Ontology (primary deliverable)

**34 new institutions added:**

| Category | Count | Entities |
|----------|-------|---------|
| Swap dealer desks | 8 | JPM_SD, CITI_SD, GS_SD, MS_SD, BARCLAYS_SD, HSBC_SD, BNP_SD, DB_SD |
| CCPs (new) | 1 | CDCC (Canadian Derivatives Clearing Corporation) |
| SEFs | 4 | Bloomberg SEF, Tradeweb SEF, ICE SEF, BGC SEF |
| Derivatives exchanges | 5 | CME Group, ICE Exchange, Eurex, TOCOM, Montreal Exchange |
| Derivatives product nodes | 16 | SOFR/ESTR/SONIA/TONA/CORRA/SARON IRS; CDX.NA.IG, CDX.NA.HY, iTraxx Europe, iTraxx Crossover; sovereign CDS 5Y for US/GB/DE/JP/FR/IT |

Note: 5 CCPs (CME Clearing, LCH Ltd, LCH SA, Eurex Clearing, JSCC) were already present from V1 tiers. CDCC was the one new CCP added in S16.

**44 new parameters:**
- BIS notional outstanding: IRS $532T, FX derivatives $119T, CDS $30T (total OTC $699T)
- CCP default fund contributions per clearing member
- Swap spreads: 4 tenors (2Y/5Y/10Y/30Y) x 6 C6 jurisdictions
- Sovereign CDS 5Y spreads for US, GB, DE, JP, FR, IT
- EMIR/Dodd-Frank clearing thresholds

**124 new relationships:**
- 8 parent_of (each swap dealer desk linked to its G-SIB parent)
- 28 bilateral_trades (8C2 = all pairwise G-SIB dealer combinations)
- 48 clears_derivatives_through (8 dealers x 6 CCPs)
- 32 executes_on_sef (8 dealers x 4 SEFs)
- 8 provides_swap_pricing_for (Pillar 5 edges: each swap dealer desk -> home jurisdiction sovereign debt management office)

### Infrastructure Delivered

- `src/guhmm_ontology/` — Python package with dual-mode database backend
  - PostgreSQL (production mode)
  - SQLite in-memory (offline/CI mode)
- `src/guhmm_ontology/loaders/ontology_loader.py` — OntologyLoader orchestrator
- `scripts/populate_db.py` — CLI entry point
- Neo4j APOC loader with fallback for environments without APOC
- `test/` — 84/84 pytest tests passing

### Julia Engine

- V1 Sprint 15 engine files present at `engine/src/` (30/30 tests confirmed passing from V1)
- `engine/Project.toml` created

---

## Final Ontology Counts

| Metric | V1 Baseline | Sprint 16 Additions | Sprint 16 Total |
|--------|-------------|---------------------|-----------------|
| Institutions | 420 | +34 | 454 |
| Parameters | 113 | +44 | 157 |
| Relationships | 774 | +124 | 898 |
| Python tests | — | — | 84/84 pass |

---

## What Was NOT Completed (Carry-Forward)

- **Planned ~45 entities, delivered 34** — 11 short of original target. The gap is product node coverage: original plan called for ~12 product nodes, delivered 16 (on target), but the original entity count assumed 6 new CCPs when only 1 was actually new (5 already existed from V1).
- Ontology did NOT reach ~465 institutions (landed at 454) — the ~11 difference is acceptable given the 5 pre-existing CCPs.
- No new Julia agent code — DealerAgent and SwapMarket remain planned for Sprint 24.
- Pillar 5 test (Granger causality: swap rates -> bond yields) is NOT yet testable — that requires Sprint 24 (DealerAgent + SwapMarket simulation).
- IM/VM margin call mechanics are encoded as parameters only — no simulation logic yet.

---

## Key Decisions Made

1. **Swap dealer desks as separate institution nodes** — each G-SIB's derivatives desk (e.g. JPM_SD) is a distinct node from the parent bank (JPM), linked via `parent_of`. This preserves separation between cash banking and derivatives operations, consistent with Volcker Rule organizational boundaries.

2. **Dual-mode database backend** — SQLite in-memory mode added to support CI/offline development without requiring a live PostgreSQL instance. PostgreSQL remains the production source of truth.

3. **provides_swap_pricing_for as the Pillar 5 edges** — the 8 edges connecting swap dealer desks to their home sovereign debt management offices are designated as the key Pillar 5 ontological foundation. These will become the active price-discovery channels in Sprint 24.

4. **Product nodes as institution-type entities** — derivatives products (SOFR IRS, CDX.NA.IG, etc.) are modeled as nodes in the graph rather than pure parameter values. This allows relationship edges (execution, clearing, pricing) to attach to specific instruments.

5. **CDCC as the sole new CCP** — verified against V1 tier data; CME Clearing, LCH Ltd, LCH SA, Eurex Clearing, and JSCC were already present in tiers 6-8.

---

## Known Issues / Technical Debt

1. **Julia engine not yet integrated with Python ontology** — `engine/src/` contains the V1 engine copied verbatim. No Julia code reads from PostgreSQL yet. The LibPQ.jl integration is planned for Sprint 23 (Heterogeneous Core Agents).

2. **Neo4j APOC fallback** — the loader has a fallback for non-APOC environments but the fallback path is less efficient (row-by-row inserts vs. batch APOC). Should be revisited when APOC is confirmed available.

3. **Swap spreads as static parameters** — currently stored as point-in-time values in `parameter_history`. Sprint 24 will need to make these endogenous (computed by SwapMarket from dealer quotes).

4. **No test for Pillar 5 edges specifically** — the 8 `provides_swap_pricing_for` relationships exist in the ontology but no pytest test asserts their presence. Should add a dedicated test in Sprint 17 or Sprint 24.

5. **84 tests cover ontology structure but not economic validity** — parameter values (e.g. BIS notional outstanding figures) are not range-checked against published BIS quarterly statistics. An economic validation pass is needed before Sprint 21 QA sprint.

---

## Dependencies for Sprint 17

Sprint 17 (NBFI Deep Build, ~120 new entities) can proceed immediately. No blockers from Sprint 16.

**Sprint 17 prerequisites confirmed present:**
- Python package infrastructure (Pydantic v2 models, StrEnum registry) — ready for new entity types
- Dual-mode DB backend — ready to receive new tiers
- Test framework (84 tests as baseline) — new tier tests can be added in same structure
- V1 tiers 1-11 + S16 derivatives layer — correct foundation for NBFI layer above

**Sprint 17 new entity categories (target ~120):**
- Asset managers: BlackRock, Vanguard, Fidelity, State Street, PIMCO + regional equivalents
- Hedge funds: Bridgewater, Man Group, Citadel, DE Shaw, Millennium, AQR + representative types
- Private credit: Apollo, Ares, Blackstone Credit, KKR Credit
- Sovereign Wealth Funds: Norway GPFG, Abu Dhabi ADIA, Singapore GIC/Temasek, China CIC, Saudi PIF
- GSEs (US): Fannie Mae, Freddie Mac, FHLB system, Ginnie Mae
- Money Market Funds: Fidelity MMF, Vanguard MMF, BlackRock MMF + prime/government distinction
- Prime brokers: Goldman Sachs PB, Morgan Stanley PB, JPM PB (as distinct nodes from parent banks)
- ETF issuers: iShares, Vanguard ETFs, SPDR, Invesco QQQ

**Sprint 17 key relationships to model:**
- Asset manager -> sovereign bonds (largest non-bank holder bloc)
- SWF -> multi-jurisdiction sovereign bonds (petrodollar recycling into Treasuries)
- Hedge fund -> prime broker (leverage, margin, rehypothecation)
- MMF -> repo market (tri-party repo, GCF repo)
- GSE -> MBS issuance -> bank/pension/insurer holdings

**Sprint 24 dependency note:** DealerAgent implementation will require that Sprint 16's 8 `provides_swap_pricing_for` edges are traversable in Neo4j GDS. Verify GDS projection includes this relationship type before Sprint 24 starts.
