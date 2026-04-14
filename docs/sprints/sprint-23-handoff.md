# Sprint 23 Handoff

**Dates**: 2026-04-01 (Phase B — Simulation Engine, Sprint 2)
**Status**: Complete

## Completed
- G-SIB Registry: 29 banks across 4 FSB buckets, 7 jurisdictions, normalized market shares (`engine/src/agents/gsib_registry.jl`, ~100 lines)
- BankingSystem wrapper: allocation (deposits/lending/bonds/QE) + aggregation (system CET1, total loans/bonds/reserves) (`engine/src/agents/banking_system.jl`, ~170 lines)
- BankAgent identity fields: name, code, jurisdiction, gsib_bucket — backward-compatible defaults (`engine/src/agents/bank.jl`, +9 lines)
- Simulation refactor: GUHMMSimulation.bank → .banking, 14-step loop handles N banks, SFC verification on aggregates (`engine/src/simulation.jl`, ~240 lines changed)
- GUHMM.jl updated: 2 new module includes, imports, re-exports, BankingSystem dispatch wrappers (`engine/src/GUHMM.jl`, +27 lines)
- 8 new tests T31-T38: registry, jurisdictions, aggregate preservation, heterogeneous surcharges, system CET1, simulation with 29 banks, capacity variation, CF propagation (`engine/test/runtests.jl`, +101 lines)
- 38/38 test groups pass (317 assertions), zero regressions on T01-T30

## Key Decisions

### Extend BankAgent Rather Than New Struct
BankAgent gains 4 identity fields (name::String, code::Symbol, jurisdiction::Symbol, gsib_bucket::Int) with keyword defaults. This preserves T03 backward compatibility and avoids duplicating 10 financial functions. All existing functions access only the original 15 fields.

### BankingSystem Wrapper Over Raw Vector
A dedicated `BankingSystem` struct wraps `Vector{BankAgent}` + `market_shares::Vector{Float64}`. Allocation logic (deposit sync, capacity-weighted lending, holdings-proportional bonds) is encapsulated here, keeping simulation.jl clean. SFC guaranteed because normalized shares sum to exactly 1.0.

### Hardcoded Registry Over PostgreSQL Loading
G-SIB parameters are hardcoded in Julia (mirroring ontology data) rather than loaded from PostgreSQL at runtime. This keeps the Julia test suite standalone (no DB dependency) and the data is relatively static (FSB annual review). Sprint 29 (calibration) will add the DB loading path.

### Allocation Rules
- **Deposits**: proportional to market share — simplest, preserves SFC
- **New lending**: capacity-weighted by `max_new_lending()` — economically meaningful (more headroom → more lending)
- **Bond purchases**: proportional to existing sovereign bond holdings — reflects HQLA demand patterns
- **QE**: proportional to sovereign bond holdings — CB buys from banks proportionally
- **Equity changes** (interest income/expense): proportional to market share

### System-Level Results for Backward Compatibility
SimulationResults struct unchanged. `cet1_ratio` records system-level RWA-weighted average (`sum(equity) / sum(rwa)`). `sovereign_bonds_bank` records total across all banks. Per-bank data accessible via `sim.banking.banks[i]` without bloating the results struct.

## Not Completed (carry forward)
- Per-jurisdiction bank filtering in multi_country.jl — all 7 country simulations currently use all 29 G-SIBs. Deferred to Sprint 29 (calibration).
- PostgreSQL loading path — hardcoded registry is sufficient for Sprint 23. Sprint 29 adds `load_gsib_cohort()` via LibPQ.jl.
- Interbank lending market — prerequisite for Sprint 24 (DealerAgent).

## Technical Debt Introduced
- **All countries share the same 29-bank population**: multi_country.jl does not filter by jurisdiction. US simulation contains ICBC, Japanese simulation contains JPM. Macro dynamics (Keen ODE) are aggregate so results are correct, but per-bank metrics are jurisdiction-mixed. Sprint 29 should filter `GSIB_REGISTRY` by country code.
- **Market shares are approximate**: sourced from public total-asset data, not from ontology parameters. Sprint 29 calibration should refine from actual balance sheet data.
- **Equity allocation by market share**: interest income/expense distributed by market share rather than by which bank originated the loan. More accurate would be loan-share-weighted for interest income. Acceptable simplification for Sprint 23.

## Dependencies for Next Sprint
- Sprint 24 (DealerAgent + SwapMarket) can use individual `BankAgent` identities from `sim.banking.banks` to assign primary dealer roles
- The `GSIBRecord` struct provides bucket and jurisdiction data needed for dealer assignment
- `BankingSystem.allocate_new_lending()` demonstrates the capacity-weighted allocation pattern that DealerAgent will extend to bond auction participation
- `SimulationConfig.sovereign_risk_weight` propagation to all banks via BankingSystem constructor is the pattern for future per-bank parameter overrides

## Files Changed
```
 engine/src/GUHMM.jl                  |  27 ++++++  (MODIFIED — 2 new includes, imports, exports)
 engine/src/agents/bank.jl            |   9 +-     (MODIFIED — 4 identity fields)
 engine/src/agents/gsib_registry.jl   | ~100 lines (NEW — 29 G-SIB static data)
 engine/src/agents/banking_system.jl  | ~170 lines (NEW — BankingSystem wrapper)
 engine/src/simulation.jl             | 210 +/-    (MODIFIED — N-bank refactor)
 engine/test/runtests.jl              | 101 +      (MODIFIED — T31-T38)
 6 files changed, ~340 insertions, ~107 deletions
```
