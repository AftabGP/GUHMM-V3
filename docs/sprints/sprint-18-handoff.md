# Sprint 18 Handoff — Real Estate + FX

**Dates**: 2026-03-31
**Status**: Complete

## Summary

Sprint 18 extends the GUHMM ontology into two domains: the mortgage/real
estate intermediation chain (Pillar 1: credit-property feedback) and the
FX dealer layer (Pillar 4: C6 swap line hierarchy).  Together these tiers
complete the institutional plumbing connecting bank credit creation to
household balance sheets (T14) and encoding the global financial cycle's
transmission mechanism at the operational level (T15).

## Cumulative Counts

| Metric | S17 | S18 | Delta |
|--------|-----|-----|-------|
| Institutions | 533 | 597 | +64 |
| Parameters | 175 | 190 | +15 |
| Relationships | 1,202 | 1,477 | +275 |
| Legal bases | 81 | 93 | +12 |
| Tiers | 1-13 | 1-15 | +2 |
| Tests | 108 | 134 | +26 |

## Completed

### Tier 14 — Real Estate Finance (32 entities)
- 7 mortgage insurers: FHA, VA_LOAN, MGIC, RADIAN, ESSENT, ARCH_MI, GENWORTH_MI
- 8 equity REITs: PROLOGIS, AMERICAN_TOWER, EQUINIX, PUBLIC_STORAGE, SIMON_PROPERTY, REALTY_INCOME, WELLTOWER, DIGITAL_REALTY
- 4 mortgage REITs: ANNALY, AGNC, STARWOOD_PROPERTY, TWO_HARBORS
- 4 international REITs: LAND_SECURITIES (GB), VONOVIA (DE), MITSUI_FUDOSAN (JP), LINK_REIT (HK)
- 5 mortgage servicers: UWM, ROCKET_MORTGAGE, LOANDEPOT, PENNYMAC, MR_COOPER
- 2 housing agencies: HUD, CFPB (FHFA already in T4)
- 2 RE index providers: NAREIT, SP_CASE_SHILLER

### Tier 15 — FX & Cross-Currency (32 entities)
- 10 G10 FX dealers: JPM_FX, CITI_FX, GS_FX, MS_FX, BARCLAYS_FX, HSBC_FX, DB_FX, UBS_FX, BNP_FX, SOCGEN_FX
- 4 EM FX correspondents: STAN_FX, CITI_EM_FX, HSBC_EM_FX, JPM_EM_FX
- 3 FX platforms: EBS_MARKET, REFINITIV_FX, BLOOMBERG_FX
- 3 FX benchmarks: WMR_FIX, ECB_FX_REF, TOKYO_FIX
- 2 FX clearing: LCH_FOREXCLEAR, CME_FX_CLEARING
- 6 XCCY basis products: XCCY_USD_EUR, XCCY_USD_JPY, XCCY_USD_GBP, XCCY_USD_CHF, XCCY_USD_CAD, XCCY_USD_AUD
- 2 FX governance: GFXC, NY_FX_COMMITTEE
- 2 FX settlement: CLSNET, HKMA_RTGS

### New Enum Values (16 total)
- InstitutionType (5): REIT, FX_DEALER, MORTGAGE_INSURER, MORTGAGE_SERVICER, FX_BENCHMARK
- RelationshipType (6): INSURES_MORTGAGES_FOR, HOLDS_MBS_OF, TRADES_FX_WITH, SETTLES_FX_THROUGH, PROVIDES_FX_PRICING_FOR, PUBLISHES_FX_BENCHMARK_FOR
- ParameterType (5): LTV_LIMIT, DTI_LIMIT, GUARANTEE_FEE, FX_TURNOVER, REIT_DIVIDEND_REQUIREMENT

### Relationships (275 edges)
- 14 mortgage insurance (MI → GSE)
- 32 MBS holdings (REIT → GSE)
- 10 origination (servicer → GSE)
- 8 supervision (FHFA/HUD/CFPB → regulated entities)
- 45 FX bilateral (C(10,2) G10 dealer pairs)
- 14 FX settlement (all desks → CLS_BANK)
- 42 FX execution (14 desks × 3 platforms)
- 70 FX pricing (10 G10 desks × 7 DMOs — Pillar 4)
- 18 FX benchmark (3 benchmarks × 6 XCCY products)
- 16 parent edges (G-SIB → FX desk, platform parents)
- 6 misc (coordination, governance)

### Parameters (15)
- Mortgage: FHA LTV (96.5%), VA LTV (100%), conforming LTV (80%), QM DTI (43%), Fannie g-fee (50bps), Freddie g-fee (48bps), Ginnie g-fee (6bps), REIT dividend (90%), PMI coverage (30%)
- FX: BIS turnover ($7.5T/day), USD share (88.5%), CLS volume ($6.6T/day), top 5 dealer share (60%), US REIT market cap ($1.3T), agency MBS outstanding ($9.2T)

### Legal Bases (12)
National Housing Act (1934), VA GI Bill (1944), TILA (1968), RESPA (1974), FIRREA (1989), PMI Cancellation Act (1998), Dodd-Frank Title XIV, QM Rule (2014), IRC §§856-860, FX Global Code (2021), BIS PFMI (2012), MiFID II FX (2018)

## Key Decisions

1. **FHFA kept in Tier 4** — FHFA already existed as `prudential_regulator` in T4 (tier_04_regulators.py).  Rather than creating a duplicate, Sprint 18 supervision edges reference the T4 entity by acronym.  HUD and CFPB added to T14 as `prudential_regulator` type to match T4 convention.

2. **FX desks in Tier 15** — Distinct from parent G-SIBs in T6 and swap desks in T6.  Follows the same desk-separation pattern as swap dealers (T6) and prime brokers (T13).  Allows future FXMarket agent (Sprint 27) to load all FX entities by tier.

3. **XCCY basis products as `derivatives_product`** — Reuses existing type from Sprint 16 product nodes.  These are the Pillar 4 equivalent of Sprint 16's IRS/CDS Pillar 5 instruments.  Cross-currency basis encodes swap line hierarchy at instrument level.

4. **Programmatic edge generation** — 275 relationships built using helper functions (_mortgage_insurance_edges, _fx_bilateral_edges, etc.) rather than hand-coded dicts.  Follows Sprint 17 pattern and prevents manual errors.

5. **70 FX pricing edges** — 10 G10 FX desks × 7 C6+DE DMOs.  These are the Pillar 4 mirror of Sprint 16's 8 `provides_swap_pricing_for` Pillar 5 edges.  Encodes: FX hedging for international sovereign investors, cross-currency basis cost, and FX transmission channel of monetary policy.

## Theoretical Grounding

### Tier 14 — Pillar 1 (Credit-Money)
- **Mian & Sufi (2014)**: credit supply expansion via relaxed MI standards was necessary condition for 2003-2006 housing bubble.  MI entities enable modelling credit enhancement → GSE securitisation → credit expansion feedback.
- **Jordà, Schularick & Taylor (2015)**: leveraged bubbles — mortgage credit growth predicts financial crises better than any other variable.
- **Turner (2015)**: credit-property feedback loop is the central amplification mechanism.  T14 operationalises this with MI→GSE→servicer→household chain.

### Tier 15 — Pillar 4 (C6 Swap Line Hierarchy)
- **Rey (2013)**: global financial cycle transmitted via FX dealer network.  10 G10 FX desks are the same G-SIBs that straddle primary dealer markets (Pillar 3) — institutional overlap is the mechanism.
- **Avdjiev et al. (2019)**: dollar dominance in cross-border lending makes FX basis a barometer of dollar funding stress.  XCCY products capture this.
- **BIS Triennial Survey (2022)**: $7.5T/day FX turnover, top 5 dealers ~60% share — oligopoly structure mirrors Pillar 3.

## Technical Debt

- Legal basis citation matching: ~80+ parameters load with NULL legal_basis_id due to hint/citation substring mismatch (pre-existing from V1, deferred to Sprint 21 QA).

## Files Changed

### New files (5)
- `src/guhmm/data/tier_14_real_estate.py` — 32 entities
- `src/guhmm/data/tier_15_fx.py` — 32 entities
- `src/guhmm/data/relationships_re_fx.py` — 275 edges
- `src/guhmm/data/parameters_re_fx.py` — 15 parameters
- `src/guhmm/data/legal_bases_re_fx.py` — 12 legal bases

### Modified files (6)
- `src/guhmm/core/enums.py` — 5 InstitutionType + 6 RelationshipType + 5 ParameterType
- `src/guhmm/data/loader.py` — import T14, T15, relationships_re_fx, parameters_re_fx, legal_bases_re_fx
- `tests/test_data_integrity.py` — 3 new S18 test classes (27 tests)
- `tests/test_database.py` — updated counts
- `scripts/populate_db.py` — _verify_sprint18() thresholds
- `CLAUDE.md` — Sprint 18 complete, Sprint 19 next

## Dependencies for Next Sprint

Sprint 19 (Production Network) can proceed — no blockers.  T14-T15 entities provide:
- Mortgage/RE chain for RealEstateAgent (Sprint 26)
- FX dealer layer for FXMarket agent (Sprint 27)
- XCCY basis products for cross-currency dynamics
