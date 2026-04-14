# Sprint 22 Handoff

**Dates**: 2026-04-01 (start of Phase B — Simulation Engine)
**Status**: Complete

## Completed
- 12 new Julia source files (1,256 lines total) implementing SFC-by-construction engine:
  - `engine/src/accounting/ledger.jl` (135 lines) — LedgerMod: double-entry bookkeeping, transfer!, create_loan!, repay_loan!, issue_bond!, pay_interest!, verify_sfc!
  - `engine/src/agents/household.jl` (55 lines) — Godley-Lavoie consumption (C = α1·YD + α2·NW)
  - `engine/src/agents/firm.jl` (53 lines) — Keen nonlinear investment function
  - `engine/src/agents/bank.jl` (92 lines) — Basel III: CET1, RWA (0% sovereign RW), HQLA, LCR, max_new_lending
  - `engine/src/agents/central_bank.jl` (46 lines) — Taylor rule, swap lines, balance sheet
  - `engine/src/agents/government.jl` (37 lines) — Deficit → bond issuance
  - `engine/src/agents/rest_of_world.jl` (43 lines) — Capital flows (interest rate differential)
  - `engine/src/agents/insurer.jl` (58 lines) — Solvency II SCR (0% sovereign spread charge)
  - `engine/src/agents/pension.jl` (46 lines) — LDI duration matching, funding ratio
  - `engine/src/dynamics/keen_ode.jl` (109 lines) — Keen-Goodwin 3D ODE (ω, λ, d), Tsit5 solver, equilibria computation
  - `engine/src/simulation.jl` (441 lines) — 14-step quarterly SFC loop with paired verification
  - `engine/src/multi_country.jl` (141 lines) — C6 + EM hierarchy, 7 countries, swap lines, hierarchy tax
- `engine/Project.toml` cleaned — removed incorrect UUIDs for unused packages
- 30/30 test groups pass (282 assertions), matching Sprint 15 test contract

## Key Decisions

### SFC by Construction (THE core V2 innovation)
V1's step 14 force-overwrote agent balance sheets to achieve SFC consistency, masking hidden accounting errors. V2 enforces SFC **by construction**:
- Every stock change goes through ledger functions (transfer!, create_loan!, repay_loan!, issue_bond!, pay_interest!)
- Step 14 is now a CHECK (verify_sfc! throws on failure), not a CORRECTION
- Paired SFC verification checks only instruments with matched asset-holder and liability-issuer

### Bank.deposits as Liability
Bank.deposits is a LIABILITY (what bank owes depositors), equal to h.deposits + f.deposits + g.deposits. `sync_bank_deposits!()` maintains this invariant after every operation.

### Interest Flow Direction
- Loan interest: f.deposits ↓, b.equity ↑ (bank income — NOT bank.deposits ↑)
- Deposit interest: h.deposits ↑, b.equity ↓ (bank expense)
- Bond interest: g.deposits ↓, b.equity ↑ (bank intermediates for ins/pen)

### SFC-Consistent Initial State
Cross-sector balanced initialization (Total FA = Total FL = 2401):
- 5 paired instrument types verified: deposits, loans, sovereign bonds, reserves, CB advances
- Unmatched items (equities, insurance claims, pension claims) excluded from SFC check

### UInt64 Hash Overflow Fix
`multi_country.jl` seed computation: `hash(country.code)` returns UInt64, overflow when added to Int64 seed. Fixed with modular arithmetic: `Int(hash(...) % typemax(Int64))`.

## Not Completed (carry forward)
- DifferentialEquations.jl StochasticDiffEq method overwriting warning — upstream package issue, non-blocking. Monitor for fix in StochasticDiffEqImplicit/StochasticDiffEqWeak.

## Technical Debt Introduced
- Insurance/pension intermediation simplified — bank intermediates all flows (premiums → bank.equity) rather than direct household→insurer transfers. Sufficient for current tests but needs refinement when implementing full insurance/pension behavioral rules.
- Keen ODE integration uses only the growth rate g from the ODE, not the full state vector. Full ODE state should drive wage share and employment dynamics in Sprint 23.

## Dependencies for Next Sprint
- Sprint 23 (Heterogeneous Core Agents) can load individual G-SIB parameters from ontology into the `BankAgent` struct
- The `SimulationConfig` struct supports sovereign_risk_weight, insurance_spread_charge, pension_haircut parameters for Monte Carlo counterfactuals
- `init_agents(config)` function can be extended to create heterogeneous agent populations

## Files Changed
```
 engine/Project.toml                  |  23 +++---
 engine/src/accounting/ledger.jl      | 135 ++++++++ (NEW)
 engine/src/agents/bank.jl            |  92 ++++++++ (NEW)
 engine/src/agents/central_bank.jl    |  46 ++++++++ (NEW)
 engine/src/agents/firm.jl            |  53 ++++++++ (NEW)
 engine/src/agents/government.jl      |  37 ++++++++ (NEW)
 engine/src/agents/household.jl       |  55 ++++++++ (NEW)
 engine/src/agents/insurer.jl         |  58 ++++++++ (NEW)
 engine/src/agents/pension.jl         |  46 ++++++++ (NEW)
 engine/src/agents/rest_of_world.jl   |  43 ++++++++ (NEW)
 engine/src/dynamics/keen_ode.jl      | 109 ++++++++ (NEW)
 engine/src/multi_country.jl          | 141 ++++++++ (NEW)
 engine/src/simulation.jl             | 441 ++++++++ (NEW)
 13 files changed, 1,279 insertions(+), 20 deletions(-)
```
