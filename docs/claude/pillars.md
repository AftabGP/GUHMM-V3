# GUHMM V2 — The 6 Pillars (Detailed)

## Pillar 1: Credit-Money Structural Impossibility

**Theoretical basis:** 97% of money created as bank debt (BoE 2014, Bundesbank 2017). Money = debt + interest, but interest is never created — system requires perpetual credit expansion.

**Julia implementation:**
- `agents/bank.jl` — `BankAgent` with `create_loan!()` that simultaneously creates asset (loan) and liability (deposit)
- `dynamics/keen_ode.jl` — Keen-Goodwin 3D ODE system: wage share (omega), employment rate (lambda), debt ratio (d)
- `accounting/ledger.jl` — double-entry bookkeeping enforcing money = debt at every step

**Key equations:**
- `d_omega/dt = omega * (Phillips(lambda) - alpha)` — wage share dynamics
- `d_lambda/dt = lambda * (kappa(pi) / nu - alpha - beta - delta)` — employment dynamics
- `d_d/dt = d * (r - kappa(pi)/nu + alpha + beta + delta) + kappa(pi) - (1 - omega)` — debt dynamics

**V1 status:** Keen ODE implemented and tested (30/30). Credit tracking works.
**V2 gap:** Interest-money accounting gap not formally tested as system-wide identity. Need to demonstrate aggregate debt must grow faster than money supply.

**Key parameters:** `KeenParameters` struct with alpha (productivity growth), beta (population growth), delta (depreciation), nu (capital-output ratio), r (interest rate), investment function params (floor, slope, coeff)

---

## Pillar 2: Sovereign Privilege Stack (STRONGEST NOVEL CONTRIBUTION)

**Theoretical basis:** Tri-sectoral compound structural demand for sovereign bonds created by regulatory design:
- Banking: Basel III 0% risk weight + Level 1 HQLA (no haircut) + 5% NSFR RSF + no large exposure limit
- Insurance: Solvency II 0% spread charge on sovereign bonds
- Pensions: LDI duration matching mandates concentrated sovereign holdings

**Julia implementation:**
- `agents/bank.jl` — `risk_weighted_assets()` excludes sovereign bonds, `hqla()` counts them at full value, `lcr()` and `nsfr()` benefit from preferential treatment, `max_new_lending()` constrained by all four ratios
- `agents/insurer.jl` — `scr()` with 0% spread charge on sovereigns, `solvency_ratio()` = own_funds / scr
- `agents/pension.jl` — `funding_ratio()` = assets / liabilities, LDI matching drives sovereign demand

**Key test:** Monte Carlo 5-scenario counterfactual. Remove each privilege individually and all together. Compound removal exceeds sum of individual effects (nonlinearity test). V1 result: hierarchy tax ~726 bps for non-C6.

**V2 expansion:** Heterogeneous banks (Sprint 23) — JPM gets Bucket 4 (2.5% G-SIB surcharge), Deutsche gets Bucket 2 (1.5%). Each bank loads parameters from ontology via `load_banks_from_ontology()`.

---

## Pillar 3: Primary Dealer Oligopoly

**Theoretical basis:** 8 banks (JPM, Citi, GS, MS, HSBC, Barclays, BNP, Deutsche) straddle 6 sovereign markets simultaneously. They are THE transmission mechanism between monetary policy and bond markets.

**V1 status:** Ontology encodes all 8 with G-SIB bucket, primary dealer status per jurisdiction, LEI identifiers. But simulation has homogeneous banks — NO dealer behavior.
**V2 plan (Sprint 24):** `DealerAgent` with:
- Inventory management (hold IRS positions, manage delta risk)
- Market-making (bid-ask spreads based on inventory + funding cost + risk premium)
- Auction participation (must bid per PD obligations)
- Information advantage (sees order flow across multiple markets)
- P&L: trading revenue = spread + carry + directional

**Critical design rule:** NEVER aggregate these 8 banks. Each must be individually modeled with jurisdiction-specific parameters from the ontology's 3,264 parameter-institution links.

---

## Pillar 4: C6 Swap Line Hierarchy

**Theoretical basis:** Permanent unlimited swap lines (since Oct 2013) between Fed-ECB-BoE-BoJ-BoC-SNB create tiered international monetary system. Countries outside the network pay a "hierarchy tax."

**Julia implementation:**
- `multi_country.jl` — `MultiCountrySimulation` with 7 country configs (US, GB, EU, JP, CA, CH + EM representative)
- `can_activate_swap_line()` — True only for C6
- Swap line cost: OIS + 25bps (standard C6 pricing)
- Hierarchy tax: HT = EM borrowing cost - C6 GDP-weighted average, computed quarterly

**V1 result:** ~726 bps mean hierarchy tax, ~6.35% of GDP cost
**V2 expansion (Sprint 29):** 20+ country instances, validate hierarchy tax against actual EMBI+ spreads, add cross-currency basis from swap line availability

---

## Pillar 5: OTC Price Discovery (CRITICAL GAP — NOT YET IMPLEMENTED)

**Theoretical basis:** $699T OTC derivatives market dominated by 8 dealers. Swap rates may lead bond yields (price discovery flows from private derivatives to public cash markets).

**V1 status:** Ontology catalogs ISDA agreements, CCPs, CSAs, LIBOR transition. ZERO derivatives in simulation. The Granger causality module exists but operates on exogenous data, not endogenous simulation dynamics.

**V2 plan:**
- Sprint 16: OTC derivatives ontology (~45 entities — dealers, CCPs, SEFs, exchanges, products)
- Sprint 24: `SwapMarket` agent generating endogenous swap rates (2Y, 5Y, 10Y, 30Y)
- Sprint 24: CDS market with sovereign CDS pricing from fiscal fundamentals + market positioning
- **THE PILLAR 5 TEST:** If simulation's swap rates Granger-cause bond yields, the model demonstrates derivatives-dominated price discovery as emergent property of dealer oligopoly structure. This is the most important computational test in the project.

---

## Pillar 6: Intervention Asymmetry

**Theoretical basis:** CB balance sheets expanded from $5T (pre-2008) to $25T+ peak while real wages stagnated. Intervention speed (crisis response) vastly exceeds withdrawal speed (normalization).

**Julia implementation:**
- `agents/central_bank.jl` — Taylor rule + QE bond purchases
- `simulation.jl` — tracks CB balance sheet expansion

**V1 status:** CB buys residual bond issuance each period. No explicit QE/QT cycles, no emergency facilities, no asymmetry index.
**V2 plan:** Implement crisis-triggered LSAP programs, emergency facilities, compare intervention speed vs. austerity speed. Compute asymmetry index = (QE expansion rate) / (QT contraction rate).

---

## How Pillars Connect

```
Pillar 1 (Credit-Money) → creates the debt that requires...
Pillar 2 (Sovereign Privilege) → regulatory demand for govt bonds, intermediated by...
Pillar 3 (Dealer Oligopoly) → 8 banks pricing via...
Pillar 5 (OTC Discovery) → derivatives market, within a hierarchy maintained by...
Pillar 4 (Swap Lines) → C6 network, with asymmetric rescue by...
Pillar 6 (Intervention) → CB balance sheets absorbing instability from Pillar 1
```

The model's thesis: these 6 pillars form a self-reinforcing system where each pillar depends on and amplifies the others. Removing any one creates nonlinear cascading effects (demonstrated by the Monte Carlo counterfactual).
